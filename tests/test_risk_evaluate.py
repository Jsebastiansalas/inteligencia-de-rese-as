import numpy as np
import pandas as pd
import pytest

from src.risk.evaluate import attended, choose, detection, difference_interval, gate


def one_day(n, day="2018-03-01", **columns):
    return pd.DataFrame({
        "order_id": [f"o{i:03d}" for i in range(n)], "dia": pd.Timestamp(day), "fallo": False, "llego": True,
        "modelo": np.arange(n, dtype=float),
    } | columns)


@pytest.mark.parametrize(("orders", "expected"), [(25, 3), (1, 1), (30, 3), (31, 4)])
def test_attended_rounds_up_each_day(orders, expected):
    assert attended(one_day(orders), "modelo", 10).sum() == expected


def test_attended_chooses_the_highest_risk_of_each_day():
    pred = pd.concat([one_day(20), one_day(10, "2018-03-02")], ignore_index=True)
    assert pred.loc[attended(pred, "modelo", 10), "modelo"].tolist() == [18, 19, 9]


def test_ties_do_not_depend_on_row_order():
    pred = one_day(30, modelo=0.5)
    shuffled = pred.sample(frac=1, random_state=0)
    chosen = [set(df.loc[attended(df, "modelo", 10), "order_id"]) for df in (pred, shuffled)]
    assert chosen[0] == chosen[1]


def test_detection_splits_late_and_never():
    pred = one_day(20)
    pred.loc[[0, 18, 19], "fallo"] = True  # atiende 18 y 19; el 0 se le escapa
    pred.loc[19, "llego"] = False
    total = detection(pred, ["modelo"], 10).loc["total"]
    assert total[["pedidos", "atendidos", "fallos", "tarde", "nunca"]].tolist() == [20, 2, 3, 2, 1]
    assert total[["modelo", "modelo_tarde", "modelo_nunca"]].tolist() == [2, 1, 1]
    assert total["azar"] == pytest.approx(0.3)
    assert total["modelo_parte"] == pytest.approx(2 / 3)


def test_month_without_failures_is_empty_not_error():
    pred = pd.concat([one_day(20), one_day(20, "2018-04-01")], ignore_index=True)
    pred.loc[19, "fallo"] = True
    table = detection(pred, ["modelo"], 10)
    assert table.index.tolist() == ["total", "2018-03", "2018-04"]
    assert np.isnan(table.loc["2018-04", "modelo_parte"]) and table.loc["total", "modelo_parte"] == 1


def season(model_hits, rule_hits):
    """Seis meses con 10 pedidos y un fallo al día. Cada función dice si se detecta ese día."""
    parts = []
    for day in pd.date_range("2018-03-01", "2018-08-31"):
        fails = np.arange(10) == 0
        scores = {name: np.where(fails, 1.0 if hit(day) else 0.0, 0.5)
                  for name, hit in [("modelo", model_hits), ("regla_ruta", rule_hits)]}
        parts.append(one_day(10, day, fallo=fails, **scores))
    return pd.concat(parts, ignore_index=True)


def test_interval_of_identical_scores_is_zero():
    pred = season(lambda d: d.day % 2 == 0, lambda d: d.day % 2 == 0)
    assert difference_interval(pred, "modelo", "regla_ruta", n=200) == (0, 0)


def test_gate_passes_with_a_clear_advantage():
    result = gate(season(lambda d: d.day % 3 > 0, lambda d: d.day % 3 == 0), "modelo", "regla_ruta")
    assert result == {"cinco_puntos": True, "intervalo": True, "cuatro_meses": True, "pasa": True}


@pytest.mark.parametrize(("failed", "model_hits", "rule_hits"), [
    ("cinco_puntos", lambda d: d.day <= 11, lambda d: d.day <= 10),
    ("cuatro_meses", lambda d: d.month <= 5 or d.day <= 5, lambda d: d.day <= 5),
    ("intervalo", lambda d: (d.day <= 18) == (d.month <= 6), lambda d: (d.day > 18) == (d.month <= 6)),
])
def test_gate_needs_the_three_conditions(failed, model_hits, rule_hits):
    result = gate(season(model_hits, rule_hits), "modelo", "regla_ruta")
    assert [k for k, ok in result.items() if not ok] == [failed, "pasa"]


def test_four_points_keep_the_rule():
    small = season(lambda d: d.day <= 11 or (d.day == 12 and d.month == 3), lambda d: d.day <= 10)
    gain = detection(small, ["modelo", "regla_ruta"]).loc["total", ["modelo_parte", "regla_ruta_parte"]]
    assert 0.035 < gain.iloc[0] - gain.iloc[1] < 0.05
    assert choose(small, "modelo", "regla_ruta") == "regla_ruta"
    clear = season(lambda d: d.day % 3 > 0, lambda d: d.day % 3 == 0)
    assert choose(clear, "modelo", "regla_ruta") == "modelo"
