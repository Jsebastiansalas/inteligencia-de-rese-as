"""Limpia las reseñas y guarda una fila por reseña única en parquet.

Uso:
    python -m src.data.clean
"""

import re
from pathlib import Path

import duckdb
import pandas as pd

from src.config import DB_PATH, REVIEWS_CLEAN_PATH

DELAY_GROUPS = ["A tiempo", "1-7 días tarde", "Más de 7 días tarde", "Sin entrega registrada"]


def normalize_text(value: object) -> str:
    """Une saltos de línea y espacios repetidos. Conserva tildes, mayúsculas y emojis."""
    if pd.isna(value):
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def combine_text(title: object, message: object) -> str:
    """Une título y mensaje. Devuelve "" si no hay ninguna letra (p. ej. "10" o "👍")."""
    parts = [p for p in (normalize_text(title), normalize_text(message)) if p]
    text = " | ".join(parts)
    return text if any(ch.isalpha() for ch in text) else ""


def delay_group(delay_days: object) -> str:
    if pd.isna(delay_days):
        return "Sin entrega registrada"
    if delay_days <= 0:
        return "A tiempo"
    return "1-7 días tarde" if delay_days <= 7 else "Más de 7 días tarde"


def sentiment_from_score(score: int) -> str:
    """Etiqueta débil: 1-2 negativo, 3 neutro, 4-5 positivo."""
    if score <= 2:
        return "negativo"
    return "neutro" if score == 3 else "positivo"


def clean_reviews(df: pd.DataFrame) -> pd.DataFrame:
    """Una fila por `review_id`, con texto normalizado y variables derivadas.

    Un mismo `review_id` puede cubrir varios pedidos del mismo cliente. Es una sola opinión,
    así que se conserva el pedido con peor entrega (sin entregar, luego el más tardío)
    y se guarda en `n_orders` cuántos pedidos cubría.
    """
    out = df.copy()
    out["n_orders"] = out.groupby("review_id")["order_id"].transform("nunique")
    out = (
        out.sort_values(
            ["review_id", "delay_days", "order_id"],
            ascending=[True, False, True],
            na_position="first",
        )
        .drop_duplicates("review_id")
        .reset_index(drop=True)
    )

    out["text"] = [
        combine_text(t, m)
        for t, m in zip(out["review_comment_title"], out["review_comment_message"], strict=True)
    ]
    out["has_text"] = out["text"] != ""
    out["text_length"] = out["text"].str.len()
    out["sentiment"] = out["review_score"].map(sentiment_from_score)
    out["is_negative"] = out["review_score"] <= 2
    out["delay_group"] = pd.Categorical(
        out["delay_days"].map(delay_group, na_action=None), categories=DELAY_GROUPS, ordered=True
    )
    # La encuesta puede salir antes de que llegue el paquete: el cliente opina mientras espera.
    out["reviewed_before_delivery"] = (
        out["review_creation_date"].dt.normalize()
        < out["order_delivered_customer_date"].dt.normalize()
    )
    return out.drop(columns=["review_comment_title", "review_comment_message"])


def main(db_path: Path = DB_PATH, out_path: Path = REVIEWS_CLEAN_PATH) -> pd.DataFrame:
    with duckdb.connect(str(db_path), read_only=True) as con:
        raw = con.execute("SELECT * FROM reviews_enriched").df()
    clean = clean_reviews(raw)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    clean.to_parquet(out_path, index=False)
    print(f"Filas originales:  {len(raw):>7,}")
    print(f"Reseñas únicas:    {len(clean):>7,}")
    print(f"Con texto útil:    {clean['has_text'].sum():>7,}")
    print(f"\nGuardado en {out_path}")
    return clean


if __name__ == "__main__":
    main()
