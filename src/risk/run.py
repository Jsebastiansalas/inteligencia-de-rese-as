"""Compara las reglas y los modelos de riesgo de retraso.

Uso:
    python -m src.risk.run develop    # comparar con los meses de desarrollo, las veces que haga falta
    python -m src.risk.run reserve    # evaluar el método elegido con los meses reservados, una vez
"""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from src.config import RISK_DIR
from src.risk.backtest import PURCHASE_RULE, REVIEW_RULES, RULES, backtest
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
    for a, b in [("logistica", rule), ("arboles", rule), (rule, PURCHASE_RULE)]:
        low, high = difference_interval(pred, a, b)
        gain = 100 * (total[f"{a}_parte"] - total[f"{b}_parte"])
        print(f"{a}: {gain:+.1f} puntos frente a {b} (IC 95 %: {100 * low:.1f} a {100 * high:.1f}) {gate(pred, a, b)}")
    print(f"Mejor regla: {rule}. Mejor modelo: {model}. Método: {choose(pred, model, rule)}\n")
    return table


def fingerprint() -> str:
    """Huella del método y del código que decide los puntajes y la medida."""
    code = [Path(__file__).with_name(f"{name}.py").read_text(encoding="utf-8")
            for name in ["orders", "features", "backtest", "evaluate"]]
    return hashlib.sha256("\n".join([METHOD, *code]).encode()).hexdigest()[:16]


def reserve(folder: Path = RISK_DIR) -> dict:
    """Segunda puerta: ¿el método elegido supera a decidir el día de la compra?

    La regresión se calcula solo para informar: ya no puede cambiar el método.
    """
    path = folder / "reserve.json"
    if path.exists() and json.loads(path.read_text(encoding="utf-8"))["huella"] != fingerprint():
        raise RuntimeError(f"Los meses reservados ya se abrieron con otro método o código ({path})")
    orders = load_orders()
    pred = backtest(orders, build_features(orders), RESERVED, "logistica")
    low, high = difference_interval(pred, METHOD, PURCHASE_RULE)
    result = {
        "huella": fingerprint(), "metodo": METHOD, "puerta": gate(pred, METHOD, PURCHASE_RULE),
        "ic95": [low, high],
        "tabla": detection(pred, [METHOD, PURCHASE_RULE, "modelo"]).round(6).to_dict("index"),
    }
    folder.mkdir(parents=True, exist_ok=True)
    pred.to_parquet(folder / "reserve.parquet", index=False)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara reglas y modelos de riesgo de retraso.")
    parser.add_argument("step", choices=["develop", "reserve"])
    if parser.parse_args().step == "reserve":
        result = reserve()
        print(result["puerta"], "IC 95 %:", [round(100 * v, 1) for v in result["ic95"]])
        print(pd.DataFrame(result["tabla"]).round(3).to_string())
        return
    table = develop()
    shares = table[[c for c in table if c.endswith("_parte")]]
    print((100 * shares).round(1).rename(columns=lambda c: c.removesuffix("_parte")).to_string())
    for kind in ["tarde", "nunca"]:
        parts = {name: round(100 * table.loc["total", f"{name}_{kind}"] / table.loc["total", kind], 1)
                 for name in [*RULES, *MODELS]}
        print(f"{kind}: {parts}")


if __name__ == "__main__":
    main()
