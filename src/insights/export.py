"""Prepara los archivos pequeños que lee el dashboard.

Contienen conteos, estimaciones y la clasificación de cada queja, sin pedidos ni identificadores de
reseña. Los únicos textos son una selección pequeña, sin señales de datos personales. Así el
dashboard se puede publicar sin los datos originales.

Uso:
    python -m src.insights.export                # todos
    python -m src.insights.export cube sellers   # solo esos
"""

import argparse

import pandas as pd

from src.classify.llm_classifier import read_jsonl, results_path
from src.classify.taxonomy import TAXONOMY
from src.classify.topics import load_complaints
from src.config import APP_DATA_DIR, GOLD_SAMPLE_PATH, REVIEWS_CLEAN_PATH
from src.data.privacy import PersonalDataFilter
from src.evaluate.quality import build_quality
from src.insights.impact import delay_effects, load_delivered
from src.insights.problems import has_topic, random_sample
from src.insights.sellers import rank_groups

CUBE_KEYS = ["fecha", "semana", "estado", "categoria", "entrega"]
NO_DELIVERY = "Sin entrega registrada"


def describe(reviews: pd.DataFrame) -> pd.DataFrame:
    """Semana, estado, categoría y entrega de cada reseña, con los nombres del dashboard."""
    return pd.DataFrame({
        "semana": reviews["review_creation_date"].dt.to_period("W-SUN").dt.start_time,
        "estado": reviews["customer_state"],
        "categoria": reviews["product_category"].fillna("sin categoría").str.replace("_", " "),
        "entrega": reviews["delay_group"].astype(str),
    })


def build_cube(reviews: pd.DataFrame) -> pd.DataFrame:
    """Reseñas, malas reseñas y suma de notas por día, estado, categoría y entrega.

    Las alertas usan la semana. Los meses y el filtro de fechas necesitan el día: una semana puede
    empezar en un mes y terminar en el siguiente.
    """
    df = describe(reviews).assign(
        fecha=reviews["review_creation_date"].dt.normalize(),
        malas=reviews["is_negative"].astype(int), nota=reviews["review_score"]
    )
    return df.groupby(CUBE_KEYS, as_index=False).agg(
        reseñas=("malas", "size"), malas=("malas", "sum"), suma_notas=("nota", "sum")
    )


def build_sellers(reviews: pd.DataFrame, min_reviews: int = 30) -> pd.DataFrame:
    """Vendedores con reseñas suficientes, con su tasa ajustada y su tasa al entregar a tiempo."""
    ranking = rank_groups(reviews, "seller_id", min_reviews)
    groups = reviews.groupby("seller_id")
    on_time = reviews[reviews["delay_group"] == "A tiempo"].groupby("seller_id")["is_negative"]
    delivered = reviews[reviews["delay_group"] != NO_DELIVERY]
    late = delivered["delay_group"].isin(["1-7 días tarde", "Más de 7 días tarde"])
    ranking["estado"] = groups["seller_state"].first()
    ranking["tasa_a_tiempo"] = on_time.mean()
    ranking["tasa_tarde"] = late.groupby(delivered["seller_id"]).mean()
    return ranking[ranking["reseñas"] >= min_reviews].reset_index()


def load_classified() -> pd.DataFrame:
    gold_ids = set(pd.read_csv(GOLD_SAMPLE_PATH)["review_id"])
    return random_sample(load_complaints(), read_jsonl(results_path("flash-lite")), gold_ids)


def build_examples(
    sample: pd.DataFrame, texts: pd.Series, exclude: set, per_topic: int = 40
) -> pd.DataFrame:
    """Reseñas de cada problema, sin las que podrían identificar a alguien.

    El identificador es un código aleatorio: tomar las primeras equivale a elegir al azar, y la
    selección no cambia al clasificar más quejas.

    Tampoco entran las de `exclude`: las de prueba, para no influir en quien las etiqueta.
    """
    privacy = PersonalDataFilter(texts)
    safe = sample[
        ~sample["review_id"].isin(exclude)
        & sample["text"].str.len().between(20, 500)
        & ~sample["text"].map(privacy.is_suspicious)
    ].sort_values("review_id")
    picked = pd.concat([safe[has_topic(safe["topics"], t)].head(per_topic) for t in TAXONOMY])
    picked = picked.drop_duplicates("review_id")
    columns = ["review_score", "topics", "severity", "summary_es", "text"]
    return describe(picked).join(picked[columns]).reset_index(drop=True)


def build_complaints(sample: pd.DataFrame) -> pd.DataFrame:
    """Una fila por queja clasificada, sin texto ni identificadores."""
    return describe(sample).join(sample[["topics", "severity", "peso"]])


def build_effects(delivered: pd.DataFrame) -> pd.DataFrame:
    """Efecto de cada grupo de demora y qué parte de los pedidos entregados representa."""
    parts = {
        "malas": delay_effects(delivered, "negative"),
        "nota": delay_effects(delivered, "review_score"),
    }
    out = pd.concat(parts, names=["medida"]).reset_index()
    out["cuota"] = out["delay_group"].map(delivered["delay_group"].value_counts(normalize=True))
    out["media"] = out["medida"].map(
        {"malas": delivered["negative"].mean(), "nota": delivered["review_score"].mean()}
    )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepara los archivos que lee el dashboard.")
    names = ["cube", "sellers", "effects", "complaints", "examples", "quality"]
    parser.add_argument("tables", nargs="*", help=f"cuáles preparar (todos si se omite): {', '.join(names)}")
    chosen = parser.parse_args().tables or names
    if unknown := set(chosen) - set(names):
        parser.error(f"no existe: {', '.join(sorted(unknown))}")

    reviews = pd.read_parquet(REVIEWS_CLEAN_PATH)
    sample = load_classified()
    gold_ids = set(pd.read_csv(GOLD_SAMPLE_PATH)["review_id"])
    texts = reviews.loc[reviews["has_text"], "text"]
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    builders = {
        "cube": lambda: build_cube(reviews),
        "sellers": lambda: build_sellers(reviews),
        "effects": lambda: build_effects(load_delivered()),
        "complaints": lambda: build_complaints(sample),
        "examples": lambda: build_examples(sample, texts, gold_ids),
        "quality": build_quality,
    }
    for name in chosen:
        table = builders[name]()
        path = APP_DATA_DIR / f"{name}.parquet"
        table.to_parquet(path, index=False)
        print(f"{name:<8} {len(table):>7,} filas {path.stat().st_size / 1024:>7,.0f} KB")


if __name__ == "__main__":
    main()
