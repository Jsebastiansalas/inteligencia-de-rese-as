"""Alertas semanales: avisan cuando un problema sube más de lo normal.

Cada semana se compara con las anteriores, nunca con las siguientes, como pasaría en la práctica.
"""

import numpy as np
import pandas as pd

WINDOW = 8  # semanas anteriores con las que se compara
MIN_REVIEWS = 100  # semanas con menos reseñas no se evalúan
THRESHOLD = 3.0  # desviaciones por encima de lo normal


def weekly_rate(dates: pd.Series, flag: pd.Series) -> pd.DataFrame:
    """Casos, total y tasa por semana (empieza en lunes), incluidas las semanas vacías."""
    week = dates.dt.to_period("W-SUN").dt.start_time
    out = flag.astype(int).groupby(week).agg(["sum", "size"])
    out.columns = ["casos", "total"]
    out = out.asfreq("7D", fill_value=0)
    out.index.name = "semana"
    out["tasa"] = out["casos"] / out["total"].where(out["total"] > 0)
    return out


def detect_spikes(
    weekly: pd.DataFrame, window: int = WINDOW, threshold: float = THRESHOLD
) -> pd.DataFrame:
    """Marca las semanas con una tasa muy superior a la de las `window` anteriores.

    La variación normal suma dos partes: el azar por tener pocas reseñas y lo que ya oscilaba la
    tasa entre semanas.
    """
    out = weekly.copy()
    valid = out["total"] >= MIN_REVIEWS
    rate = out["tasa"].where(valid)
    past = rate.shift(1).rolling(window, min_periods=window // 2)
    out["esperada"] = past.median()
    chance = out["esperada"] * (1 - out["esperada"]) / out["total"].where(valid)
    # Desviación absoluta mediana: una subida anterior no esconde la siguiente
    spread = past.apply(lambda x: 1.4826 * np.nanmedian(np.abs(x - np.nanmedian(x))), raw=True)
    out["z"] = (rate - out["esperada"]) / np.sqrt(chance + spread**2)
    out["alerta"] = out["z"] > threshold
    return out
