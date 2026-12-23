"""Conexión con el LLM. Para usar otro proveedor basta con otra clase con el método `generate`."""

import os
from dataclasses import dataclass
from typing import Protocol

from dotenv import load_dotenv
from pydantic import BaseModel

from src.config import ROOT

RETRY_STATUS = {408, 429, 500, 502, 503, 504}


@dataclass(frozen=True)
class ModelSpec:
    model_id: str
    thinking: str  # el nivel más bajo que admite cada modelo
    price_in: float  # USD por millón de tokens, nivel de pago
    price_out: float  # incluye los tokens de razonamiento


# Precios consultados el 21-12-2026 en aistudio.google.com/docs/pricing.
# Los de Flash se duplican desde el 1-1-2027 (1,50 y 7,50).
MODELS = {
    "flash-lite": ModelSpec("gemini-3.5-flash-lite", "minimal", 0.30, 2.50),
    "flash": ModelSpec("gemini-3.8-flash", "low", 0.75, 3.75),
}


@dataclass(frozen=True)
class LLMResponse:
    text: str
    input_tokens: int
    output_tokens: int


class RetryableError(Exception):
    """Fallo pasajero: límite de uso, servidor ocupado o conexión caída."""


class LLMClient(Protocol):
    def generate(self, system: str, prompt: str, schema: type[BaseModel]) -> LLMResponse: ...


class GeminiClient:
    def __init__(
        self, spec: ModelSpec, api_key: str | None = None, base_url: str | None = None,
        timeout: float = 60, max_output_tokens: int | None = None,
    ):
        from google import genai  # importación lenta

        load_dotenv(ROOT / ".env")
        api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise SystemExit(
                "Falta GEMINI_API_KEY. Copia .env.example como .env y pon ahí tu clave de "
                "https://aistudio.google.com"
            )
        self.spec = spec
        self.timeout = timeout
        self.generation = {"thinking_level": spec.thinking}
        if max_output_tokens:
            self.generation["max_output_tokens"] = max_output_tokens
        # Un solo intento por llamada: los reintentos los hace el clasificador, que avisa en
        # pantalla. Los del SDK son silenciosos y también gastan cuota.
        options = {"retry_options": {"attempts": 1}}
        if base_url:
            options["base_url"] = base_url
        self._client = genai.Client(api_key=api_key, http_options=options)

    def generate(self, system: str, prompt: str, schema: type[BaseModel]) -> LLMResponse:
        try:
            result = self._client.interactions.create(
                model=self.spec.model_id,
                system_instruction=system,
                input=prompt,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema.model_json_schema(),
                },
                generation_config=self.generation,
                store=False,  # no guardar la conversación en los servidores
                timeout=self.timeout,
            )
        except Exception as error:
            status = getattr(error, "status_code", None)
            connection_failed = "Connection" in type(error).__name__ or "Timeout" in type(error).__name__
            if status in RETRY_STATUS or (status is None and connection_failed):
                raise RetryableError(f"{type(error).__name__} ({status or 'sin conexión'})") from error
            raise
        usage = result.usage
        return LLMResponse(
            text=result.output_text or "",
            input_tokens=(usage and usage.total_input_tokens) or 0,
            output_tokens=((usage and usage.total_output_tokens) or 0)
            + ((usage and usage.total_thought_tokens) or 0),
        )
