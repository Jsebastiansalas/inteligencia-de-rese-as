"""Prepara los archivos pequeños que lee el dashboard.

Solo contienen conteos y estimaciones, sin textos ni pedidos sueltos. Así el dashboard se puede
publicar sin los datos originales.

Uso:
    python -m src.insights.export
"""

import pandas as pd

from src.config import APP_DATA_DIR, REVIEWS_CLEAN_PATH
from src.insights.impact import delay_effects, load_delivered
from src.insights.sellers import rank_groups

CUBE_KEYS = ["semana", "estado", "categoria", "entrega"]


def build_cube(reviews: pd.DataFrame) -> pd.DataFrame:
    """Reseñas, malas reseñas y suma de notas por semana, estado, categoría y entrega."""
    df = pd.DataFrame({
        "semana": reviews["review_creation_date"].dt.to_period("W-SUN").dt.start_time,
        "estado": reviews["customer_state"],
        "categoria": reviews["product_category"].fillna("sin categoría").str.replace("_", " "),
        "entrega": reviews["delay_group"].astype(str),
        "malas": reviews["is_negative"].astype(int),
        "nota": reviews["review_score"],
    })
    return df.groupby(CUBE_KEYS, as_index=False).agg(
        reseñas=("malas", "size"), malas=("malas", "sum"), suma_notas=("nota", "sum")
    )


def build_sellers(reviews: pd.DataFrame, min_reviews: int = 30) -> pd.DataFrame:
    """Vendedores con reseñas suficientes, con su tasa ajustada y su tasa al entregar a tiempo."""
    ranking = rank_groups(reviews, "seller_id", min_reviews)
    groups = reviews.groupby("seller_id")
    on_time = reviews[reviews["delay_group"] == "A tiempo"].groupby("seller_id")["is_negative"]
    late = reviews["delay_group"].isin(["1-7 días tarde", "Más de 7 días tarde"])
    ranking["estado"] = groups["seller_state"].first()
    ranking["tasa_a_tiempo"] = on_time.mean()
    ranking["tasa_tarde"] = late.groupby(reviews["seller_id"]).mean()
    return ranking[ranking["reseñas"] >= min_reviews].reset_index()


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
    reviews = pd.read_parquet(REVIEWS_CLEAN_PATH)
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    tables = {
        "cube": build_cube(reviews),
        "sellers": build_sellers(reviews),
        "effects": build_effects(load_delivered()),
    }
    for name, table in tables.items():
        path = APP_DATA_DIR / f"{name}.parquet"
        table.to_parquet(path, index=False)
        print(f"{name:<8} {len(table):>7,} filas {path.stat().st_size / 1024:>7,.0f} KB")


if __name__ == "__main__":
    main()
