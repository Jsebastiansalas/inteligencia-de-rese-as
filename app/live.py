"""Clasificación de una reseña para la demo, con límites para no agotar la cuota de la clave."""

import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

import streamlit as st

from src.classify.llm import LLMClient, ModelSpec, RetryableError
from src.classify.prompts import (
    SYSTEM_PROMPT,
    BatchResponse,
    ReviewLabel,
    build_prompt,
    parse_response,
)
from src.data.privacy import mask_personal_data

MAX_CHARS = 500
MAX_OUTPUT_TOKENS = 1000  # una respuesta normal usa unos 100; evita que un texto malicioso gaste más
PER_VISIT = 10
RETRY_WAIT = 2  # segundos
SHARED_LIMITS = {60: 5, 24 * 3600: 100}  # segundos -> peticiones entre todos los visitantes


class LimitReached(Exception):
    """Se alcanzó uno de los límites de uso compartidos."""


class UsageLimit:
    """Cuenta las peticiones de todos los visitantes. Se reinicia si se reinicia la app."""

    def __init__(self, limits: dict[int, int], clock: Callable[[], float] = time.monotonic):
        self.limits, self.clock = limits, clock
        self.calls: deque[float] = deque()
        self.lock = threading.Lock()  # cada visitante corre en su propio hilo

    def take(self) -> None:
        with self.lock:
            now = self.clock()
            while self.calls and now - self.calls[0] >= max(self.limits):
                self.calls.popleft()
            for seconds, maximum in self.limits.items():
                if sum(now - call < seconds for call in self.calls) >= maximum:
                    raise LimitReached("minuto" if seconds <= 60 else "día")
            self.calls.append(now)


@st.cache_resource
def shared_limit() -> UsageLimit:
    return UsageLimit(SHARED_LIMITS)


@dataclass(frozen=True)
class Result:
    label: ReviewLabel
    text: str  # lo que se envió, ya sin correos ni números largos
    seconds: float
    usd: float


def classify_one(
    text: str, client: LLMClient, spec: ModelSpec, limit: UsageLimit, attempts: int = 2
) -> Result:
    """Clasifica con el mismo prompt que las quejas del estudio. Cada intento gasta cupo."""
    text = mask_personal_data(text.strip()[:MAX_CHARS])
    for attempt in range(1, attempts + 1):
        limit.take()
        started = time.monotonic()
        try:
            response = client.generate(SYSTEM_PROMPT, build_prompt([text]), BatchResponse)
            seconds = time.monotonic() - started
            labels = parse_response(response.text, 1)
            if labels:
                cost = response.input_tokens * spec.price_in + response.output_tokens * spec.price_out
                return Result(labels[1], text, seconds, cost / 1e6)
            error = RetryableError("respuesta con formato inválido")
        except RetryableError as failure:
            error = failure
        if attempt < attempts:
            time.sleep(RETRY_WAIT)
    raise error
