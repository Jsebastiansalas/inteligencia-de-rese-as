"""Compara las reglas y los modelos de riesgo de retraso.

Uso:
    python -m src.risk.run develop    # comparar con los meses de desarrollo, las veces que haga falta
"""

import argparse

import pandas as pd

from src.risk.backtest import REVIEW_RULES, RULES, backtest
from src.risk.evaluate import choose, detection, difference_interval, gate
from src.risk.features import build_features
from src.risk.orders import load_orders

DEVELOPMENT = list(pd.date_range("2017-10-01", "2018-02-01", freq="MS"))
RESERVED = list(pd.date_range("2018-03-01", "2018-08-01", freq="MS"))
MODELS = ["logistica", "arboles"]
METHOD = "regla_plazo"  # elegido con los meses de desarrollo; motivos en specs/001-riesgo-de-retraso/decisions.md
TREES_GAIN = 0.02  # lo que deben mejorar los árboles para preferirlos a la regresión


def develop(months: list[pd.Timestamp] = DEVELOPMENT) -> pd.DataFrame:
    """Parte de los fallos detectados por cada candidato al atender el 10 %."""
    if max(months) >= RESERVED[0]:
        raise ValueError(f"{max(months):%Y-%m} es un mes reservado: no se puede usar para elegir")
    orders = load_orders()
    features = build_features(orders)
    preds = {m: backtest(orders, features, months, m) for m in MODELS}
    pred = preds[MODELS[0]].drop(columns="modelo").assign(**{m: p["modelo"] for m, p in preds.items()})
    table = detection(pred, [*RULES, *MODELS])
    total = table.loc["total"]
    rule = max(REVIEW_RULES, key=lambda name: total[name])
    model = "arboles" if total["arboles_parte"] - total["logistica_parte"] >= TREES_GAIN else "logistica"
    for a, b in [("logistica", rule), ("arboles", rule), (rule, "regla_compra")]:
        low, high = difference_interval(pred, a, b)
        gain = 100 * (total[f"{a}_parte"] - total[f"{b}_parte"])
        print(f"{a}: {gain:+.1f} puntos frente a {b} (IC 95 %: {100 * low:.1f} a {100 * high:.1f}) {gate(pred, a, b)}")
    print(f"Mejor regla: {rule}. Mejor modelo: {model}. Método: {choose(pred, model, rule)}\n")
    return table


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara reglas y modelos de riesgo de retraso.")
    parser.add_argument("step", choices=["develop"])
    parser.parse_args()
    table = develop()
    shares = table[[c for c in table if c.endswith("_parte")]]
    print((100 * shares).round(1).rename(columns=lambda c: c.removesuffix("_parte")).to_string())
    for kind in ["tarde", "nunca"]:
        parts = {name: round(100 * table.loc["total", f"{name}_{kind}"] / table.loc["total", kind], 1)
                 for name in [*RULES, *MODELS]}
        print(f"{kind}: {parts}")


if __name__ == "__main__":
    main()
