"""Ranking de los problemas según la clasificación del LLM: volumen, gravedad y evolución.

El LLM clasifica las quejas por orden de `review_id`, que es un código aleatorio. Por eso, aunque
no haya terminado, lo clasificado equivale a una muestra al azar de todas las quejas.
"""

import numpy as np
import pandas as pd

from src.classify.taxonomy import TAXONOMY


def random_sample(complaints: pd.DataFrame, labels: pd.DataFrame, gold_ids: set) -> pd.DataFrame:
    """Quejas clasificadas que forman una muestra al azar, con su `peso` en el total.

    Las reseñas de prueba se clasificaron aparte y hay más de unas notas que de otras: solo entran
    si el recorrido por orden ya las alcanzó.
    """
    out = complaints.merge(labels[["review_id", "topics", "severity", "summary_es"]], on="review_id")
    reached = out.loc[~out["review_id"].isin(gold_ids), "review_id"].max()
    out = out[out["review_id"] <= reached].reset_index(drop=True)
    return out.assign(peso=len(complaints) / len(out))


def has_topic(topics: pd.Series, topic: str) -> pd.Series:
    return topics.map(lambda values: topic in values).astype(bool)


def rank_problems(complaints: pd.DataFrame) -> pd.DataFrame:
    """Ordena los problemas por prioridad: parte de las quejas x gravedad media (1 a 3).

    Una queja puede tener varios problemas, así que las cuotas suman más de 1.
    """
    rows = {}
    for topic, (name, _) in TAXONOMY.items():
        has = has_topic(complaints["topics"], topic)
        share = has.mean()
        rows[topic] = {
            "problema": name,
            "quejas": int(has.sum()),
            "cuota": share,
            "margen": 1.96 * np.sqrt(share * (1 - share) / len(complaints)),
            "gravedad": complaints.loc[has, "severity"].mean() if has.any() else 0.0,
            "no_a_tiempo": (complaints.loc[has, "entrega"] != "A tiempo").mean() if has.any() else 0.0,
        }
    out = pd.DataFrame.from_dict(rows, orient="index")
    out["prioridad"] = out["cuota"] * out["gravedad"]
    return out.sort_values("prioridad", ascending=False)


def rate_over_time(complaints: pd.DataFrame, reviews: pd.Series, topic: str) -> pd.DataFrame:
    """Quejas estimadas de un problema por cada 100 reseñas, por trimestre.

    `reviews` es el número total de reseñas por semana. Se divide por todas las reseñas y no por
    las quejas: así, que baje un problema no hace subir a los demás.
    """
    has = has_topic(complaints["topics"], topic)
    cases = complaints[has].groupby(complaints["semana"].dt.to_period("Q"))["peso"].agg(["sum", "size"])
    total = reviews.groupby(reviews.index.to_period("Q")).sum()
    out = pd.DataFrame({"total": total}).join(cases).fillna(0)
    out["tasa"] = 100 * out["sum"] / out["total"]
    out["margen"] = 1.96 * out["tasa"] / np.sqrt(out["size"].where(out["size"] > 0))
    return out[["tasa", "margen", "size", "total"]].rename(columns={"size": "quejas"})
