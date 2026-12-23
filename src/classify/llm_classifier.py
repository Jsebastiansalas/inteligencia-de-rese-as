"""Clasifica reseñas con un LLM, por lotes y sin repetir las que ya están hechas.

Uso:
    python -m src.classify.llm_classifier --data gold --model flash-lite --limit 20
    python -m src.classify.llm_classifier --data complaints --model flash-lite

Se puede interrumpir y volver a lanzar: continúa donde quedó.
"""

import argparse
import hashlib
import json
import random
import time
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from src.classify.llm import (
    MODELS,
    GeminiClient,
    LLMClient,
    LLMResponse,
    ModelSpec,
    RetryableError,
)
from src.classify.prompts import SYSTEM_PROMPT, BatchResponse, build_prompt, parse_response
from src.config import GOLD_SAMPLE_PATH, LLM_DIR
from src.data.privacy import mask_personal_data

MAX_ATTEMPTS = 5


def config_id(spec: ModelSpec) -> str:
    """Cambia si cambian el modelo, el prompt o el formato: así no se mezclan versiones."""
    parts = [spec.model_id, spec.thinking, SYSTEM_PROMPT, json.dumps(BatchResponse.model_json_schema())]
    return hashlib.sha256("\x00".join(parts).encode()).hexdigest()[:10]


def results_path(model: str) -> Path:
    return LLM_DIR / f"{model}_{config_id(MODELS[model])}.jsonl"


def usage_path(results: Path) -> Path:
    return results.with_name(results.stem + "_usage.jsonl")


def read_jsonl(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    rows = []
    # Una interrupción puede cortar una letra con tilde: sin `replace` no se podría leer el archivo
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue  # línea a medias por una interrupción: esa parte se vuelve a pedir
    return pd.DataFrame(rows)


def append_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    needs_newline = path.exists() and path.stat().st_size and not path.read_bytes().endswith(b"\n")
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write("\n" if needs_newline else "")
        f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def call_with_retries(
    client: LLMClient, prompt: str, sleep: Callable = time.sleep
) -> tuple[LLMResponse, float]:
    """Respuesta y segundos que tardó. Reintenta los fallos pasajeros con esperas crecientes.

    El tiempo es solo el del intento que funcionó: las esperas dependen de la saturación.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        started = time.monotonic()
        try:
            response = client.generate(SYSTEM_PROMPT, prompt, BatchResponse)
            return response, time.monotonic() - started
        except RetryableError as error:
            if attempt == MAX_ATTEMPTS:
                raise
            wait = min(60, 5 * 2 ** (attempt - 1)) + random.uniform(0, 2)
            print(f"  {error}. Reintento en {wait:.0f} s", flush=True)
            sleep(wait)


def classify(
    reviews: pd.DataFrame,
    client: LLMClient,
    path: Path,
    batch_size: int = 20,
    rpm: float = 10,
    sleep: Callable = time.sleep,
) -> pd.DataFrame:
    """Clasifica las reseñas que falten y guarda cada lote al terminar.

    `reviews` necesita `review_id` y `text`, ya sin datos personales. Las reseñas que el modelo
    omite o responde mal se piden otra vez en lotes más pequeños.
    """
    done = read_jsonl(path)
    done_ids = set(done["review_id"]) if len(done) else set()
    pending = reviews[~reviews["review_id"].isin(done_ids)]
    last_call = -float("inf")

    for size in (batch_size, max(1, batch_size // 4), 1):
        failed = []
        for start in range(0, len(pending), size):
            batch = pending.iloc[start : start + size]
            sleep(max(0, last_call + 60 / rpm - time.monotonic()))
            last_call = time.monotonic()
            prompt = build_prompt(batch["text"].tolist())
            response, seconds = call_with_retries(client, prompt, sleep)
            labels = parse_response(response.text, len(batch))

            rows = []
            for i, review_id in enumerate(batch["review_id"], start=1):
                if i in labels:
                    rows.append({"review_id": review_id, **labels[i].model_dump(exclude={"id"})})
                else:
                    failed.append(review_id)
            append_jsonl(path, rows)
            append_jsonl(usage_path(path), [{
                "reviews": len(rows), "input_tokens": response.input_tokens,
                "output_tokens": response.output_tokens, "seconds": round(seconds, 2),
            }])
            print(f"  {min(start + size, len(pending)):,}/{len(pending):,}", flush=True)
        pending = pending[pending["review_id"].isin(failed)]
        if pending.empty:
            break
        print(f"  {len(pending)} reseñas sin respuesta válida en lotes de {size}")

    results = read_jsonl(path)
    if len(results):
        results = results[results["review_id"].isin(reviews["review_id"])]
    return results


def cost_summary(usage: pd.DataFrame, spec: ModelSpec) -> dict[str, float]:
    """Lo que costaría en el nivel de pago, contando también los reintentos."""
    totals = usage.sum()
    cost = (totals["input_tokens"] * spec.price_in + totals["output_tokens"] * spec.price_out) / 1e6
    per_1000 = 1000 / totals["reviews"] if totals["reviews"] else float("nan")
    return {
        "usd_total": cost,
        "usd_por_1000": cost * per_1000,
        "segundos_por_1000": totals["seconds"] * per_1000,
    }


def load_reviews(data: str) -> pd.DataFrame:
    if data == "gold":
        return pd.read_csv(GOLD_SAMPLE_PATH)[["review_id", "text"]]  # ya sin datos personales
    from src.classify.topics import load_complaints

    df = load_complaints()[["review_id", "text"]]
    return df.assign(text=df["text"].map(mask_personal_data))


def main() -> None:
    parser = argparse.ArgumentParser(description="Clasifica reseñas con Gemini.")
    parser.add_argument("--data", choices=["gold", "complaints"], default="gold")
    parser.add_argument("--model", choices=list(MODELS), default="flash-lite")
    parser.add_argument("--limit", type=int, help="solo las primeras N reseñas, para probar")
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--rpm", type=float, default=10, help="peticiones por minuto como máximo")
    args = parser.parse_args()

    reviews = load_reviews(args.data).head(args.limit)
    spec, path = MODELS[args.model], results_path(args.model)
    client = GeminiClient(spec)
    print(f"{len(reviews):,} reseñas con {spec.model_id}", flush=True)
    try:
        results = classify(reviews, client, path, args.batch_size, args.rpm)
    except RetryableError as error:
        raise SystemExit(
            f"\nDetenido: {error}. Lo hecho está guardado. Si es el límite diario, mira tu cuota en "
            "https://aistudio.google.com/rate-limit y vuelve a lanzar el mismo comando más tarde."
        ) from error

    print(f"\n{len(results):,} de {len(reviews):,} clasificadas · {path}")
    usage = read_jsonl(usage_path(path))
    if len(usage):
        for name, value in cost_summary(usage, spec).items():
            print(f"{name}: {value:.4f}")
        print("(costo equivalente en el nivel de pago, sumando todo lo hecho con este modelo)")


if __name__ == "__main__":
    main()
