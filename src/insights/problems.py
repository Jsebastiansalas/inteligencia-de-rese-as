"""Ranking de los problemas según la clasificación del LLM: volumen, gravedad y tendencia."""

import pandas as pd

from src.classify.taxonomy import TAXONOMY


def explode_topics(reviews: pd.DataFrame) -> pd.DataFrame:
    """Una fila por reseña y problema. Una reseña con dos problemas aparece dos veces."""
    out = reviews.explode("topics").dropna(subset=["topics"])
    return out.rename(columns={"topics": "topic"})


def rank_problems(reviews: pd.DataFrame, recent_days: int = 90) -> pd.DataFrame:
    """Ordena los problemas por quejas x gravedad media.

    `tendencia` es la cuota del problema en los últimos `recent_days` días menos la que tenía en
    los `recent_days` anteriores, en puntos porcentuales.
    """
    dates = reviews["review_creation_date"]
    recent = dates > dates.max() - pd.Timedelta(days=recent_days)
    before = ~recent & (dates > dates.max() - pd.Timedelta(days=2 * recent_days))
    rows = {}
    for topic, (name, _) in TAXONOMY.items():
        has = reviews["topics"].map(lambda topics, t=topic: t in topics)
        rows[topic] = {
            "problema": name,
            "quejas": int(has.sum()),
            "cuota": has.mean(),
            "gravedad": reviews.loc[has, "severity"].mean() if has.any() else 0.0,
            "tendencia": 100 * (has[recent].mean() - has[before].mean()),
        }
    out = pd.DataFrame.from_dict(rows, orient="index")
    out["prioridad"] = out["quejas"] * out["gravedad"]
    return out.sort_values("prioridad", ascending=False)
