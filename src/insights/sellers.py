"""Qué vendedores (o categorías) reciben más malas reseñas de lo esperable.

Con pocas reseñas, un porcentaje alto puede ser mala suerte. Por eso cada tasa se acerca a la
media general, más cuanto menos datos hay (Bayes empírico con una distribución beta).
"""

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import betaln
from scipy.stats import beta


def fit_prior(negatives: np.ndarray, totals: np.ndarray) -> tuple[float, float]:
    """Parámetros de la beta que mejor explican cómo varían las tasas entre grupos."""

    def loss(params: np.ndarray) -> float:
        a, b = np.exp(params)
        return -np.sum(betaln(negatives + a, totals - negatives + b) - betaln(a, b))

    rate = negatives.sum() / totals.sum()
    result = minimize(loss, np.log([10 * rate, 10 * (1 - rate)]), method="Nelder-Mead")
    a, b = np.exp(result.x)
    return float(a), float(b)


def rank_groups(df: pd.DataFrame, by: str, min_reviews: int = 30) -> pd.DataFrame:
    """Tasa de malas reseñas por grupo, ajustada, y si supera con claridad la general."""
    groups = df.dropna(subset=[by]).groupby(by)["is_negative"].agg(reseñas="size", negativas="sum")
    a, b = fit_prior(groups["negativas"].to_numpy(), groups["reseñas"].to_numpy())
    overall = groups["negativas"].sum() / groups["reseñas"].sum()
    post_a, post_b = groups["negativas"] + a, groups["reseñas"] - groups["negativas"] + b

    groups["tasa"] = groups["negativas"] / groups["reseñas"]
    groups["tasa_ajustada"] = post_a / (post_a + post_b)
    groups["tasa_minima"] = beta.ppf(0.025, post_a, post_b)  # límite bajo del intervalo del 95 %
    groups["exceso"] = groups["negativas"] - overall * groups["reseñas"]
    groups["destaca"] = (groups["tasa_minima"] > overall) & (groups["reseñas"] >= min_reviews)
    return groups.sort_values("exceso", ascending=False)
