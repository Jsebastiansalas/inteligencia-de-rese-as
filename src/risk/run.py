"""Compara las reglas y los modelos de riesgo de retraso.

Uso:
    python -m src.risk.run develop    # comparar con los meses de desarrollo, las veces que haga falta
"""

import argparse

import pandas as pd

from src.risk.backtest import RULES, backtest
from src.risk.evaluate import detection, difference_interval
from src.risk.features import build_features
from src.risk.orders import load_orders

DEVELOPMENT = list(pd.date_range("2017-10-01", "2018-02-01", freq="MS"))
RESERVED = list(pd.date_range("2018-03-01", "2018-08-01", freq="MS"))
MODELS = ["logistica", "arboles"]


def develop(months: list[pd.Timestamp] = DEVELOPMENT) -> pd.DataFrame:
    """Parte de los fallos detectados por cada candidato al atender el 10 %."""
    if max(months) >= RESERVED[0]:
        raise ValueError(f"{max(months):%Y-%m} es un mes reservado: no se puede usar para elegir")
    orders = load_orders()
    features = build_features(orders)
    preds = {m: backtest(orders, features, months, m) for m in MODELS}
    pred = preds[MODELS[0]].drop(columns="modelo").assign(**{m: p["modelo"] for m, p in preds.items()})
    table = detection(pred, [*RULES, *MODELS])
    best = table.loc["total", [f"{r}_parte" for r in RULES]].astype(float).idxmax().removesuffix("_parte")
    for model in MODELS:
        low, high = difference_interval(pred, model, best)
        gain = table.loc["total", f"{model}_parte"] - table.loc["total", f"{best}_parte"]
        print(f"{model}: {100 * gain:+.1f} puntos frente a {best} (IC 95 %: {100 * low:.1f} a {100 * high:.1f})")
    return table


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara reglas y modelos de riesgo de retraso.")
    parser.add_argument("step", choices=["develop"])
    parser.parse_args()
    table = develop()
    shares = table[[c for c in table if c.endswith("_parte")]]
    print((100 * shares).round(1).rename(columns=lambda c: c.removesuffix("_parte")).to_string())


if __name__ == "__main__":
    main()
