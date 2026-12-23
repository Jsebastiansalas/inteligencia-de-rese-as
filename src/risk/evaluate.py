"""Cuántos fallos se detectan al atender cada día los pedidos con más riesgo, y si basta.

La puerta de decisión es el requisito R10 de specs/001-riesgo-de-retraso/spec.md.
"""

import numpy as np
import pandas as pd

from src.config import SEED

MIN_GAIN = 0.05  # ventaja mínima, en parte de los fallos
MIN_MONTHS = 4


def attended(pred: pd.DataFrame, score: str, percent: int) -> pd.Series:
    """Los pedidos con más riesgo de cada día. Los empates los decide el identificador."""
    order = pred.sort_values(["dia", score, "order_id"], ascending=[True, False, True])
    by_day = order.groupby("dia")["order_id"]
    limit = -(-by_day.transform("size") * percent // 100)  # división entera hacia arriba
    return (by_day.cumcount() < limit).reindex(pred.index)


def detection(pred: pd.DataFrame, scores: list[str], percent: int = 10) -> pd.DataFrame:
    """Fallos detectados en total y por mes. `_parte` es la proporción sobre los fallos del periodo."""
    late, never = pred["fallo"] & pred["llego"], pred["fallo"] & ~pred["llego"]
    by_day = pred.groupby("dia")
    chosen = -(-by_day["fallo"].transform("size") * percent // 100)
    columns = {
        "pedidos": 1, "atendidos": attended(pred, scores[0], percent), "fallos": pred["fallo"],
        "tarde": late, "nunca": never, "azar": pred["fallo"] * chosen / by_day["fallo"].transform("size"),
    }
    for score in scores:
        mask = attended(pred, score, percent)
        columns |= {score: mask & pred["fallo"], f"{score}_tarde": mask & late, f"{score}_nunca": mask & never}
    counts = pd.DataFrame(columns, index=pred.index).astype(float)
    months = counts.groupby(pred["dia"].dt.strftime("%Y-%m")).sum()
    table = pd.concat([counts.sum().to_frame("total").T, months]).rename_axis("periodo")
    for score in ["azar", *scores]:
        table[f"{score}_parte"] = table[score] / table["fallos"].where(table["fallos"] > 0)
    return table


def difference_interval(
    pred: pd.DataFrame, a: str, b: str, percent: int = 10, n: int = 2000
) -> tuple[float, float]:
    """Intervalo del 95 % de la ventaja de `a` sobre `b`, remuestreando semanas completas."""
    weekly = pd.DataFrame({
        "extra": pred["fallo"] * (attended(pred, a, percent).astype(int) - attended(pred, b, percent).astype(int)),
        "fallos": pred["fallo"].astype(int),
    }).groupby(pred["dia"].dt.to_period("W-SUN")).sum().to_numpy()
    picks = np.random.default_rng(SEED).integers(0, len(weekly), (n, len(weekly)))
    extra, failures = weekly[picks].sum(axis=1).T
    low, high = np.quantile(extra / failures, [0.025, 0.975])
    return float(low), float(high)


def gate(pred: pd.DataFrame, a: str, b: str) -> dict[str, bool]:
    """¿Supera `a` a `b`? Las tres condiciones de R10 al atender el 10 %, y si se cumplen todas."""
    table = detection(pred, [a, b])
    gain = table[f"{a}_parte"] - table[f"{b}_parte"]
    result = {
        "cinco_puntos": bool(gain["total"] >= MIN_GAIN),
        "intervalo": difference_interval(pred, a, b)[0] > 0,
        "cuatro_meses": bool((gain.drop("total") > 0).sum() >= MIN_MONTHS),
    }
    return result | {"pasa": all(result.values())}


def choose(pred: pd.DataFrame, model: str, rule: str) -> str:
    """El modelo solo se queda si supera a la regla con claridad."""
    return model if gate(pred, model, rule)["pasa"] else rule
