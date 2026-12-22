import numpy as np
import pandas as pd
import pytest

from src.insights.alerts import detect_spikes, weekly_rate
from src.insights.impact import ON_TIME, delay_effects, scenario, within_seller
from src.insights.problems import explode_topics, rank_problems
from src.insights.sellers import rank_groups

LATE = "Más de 7 días tarde"


@pytest.fixture(scope="module")
def orders():
    """Pedidos simulados: la demora suma 0,5 y hay vendedores peores que además se retrasan más."""
    rng = np.random.default_rng(0)
    n = 20_000
    seller = rng.integers(0, 50, n)
    bad = seller < 25
    late = rng.random(n) < np.where(bad, 0.4, 0.1)
    p = 0.05 + 0.3 * bad + 0.5 * late
    return pd.DataFrame({
        "seller_id": seller.astype(str), "bad": bad.astype(int),
        "delay_group": np.where(late, LATE, ON_TIME),
        "negative": (rng.random(n) < p).astype(int),
        "log_price": rng.normal(size=n), "log_freight": rng.normal(size=n),
        "month": rng.choice(["2018-01", "2018-02"], n),
    })


def test_controls_remove_confounding(orders):
    raw = delay_effects(orders, "negative", controls=None).loc[LATE, "efecto"]
    adjusted = delay_effects(orders, "negative", controls="bad").loc[LATE]
    assert raw > 0.57  # sin controles atribuye a la demora parte de la culpa del vendedor
    assert adjusted["efecto"] == pytest.approx(0.5, abs=0.03)
    assert adjusted["ic95_bajo"] < adjusted["efecto"] < adjusted["ic95_alto"]


def test_within_seller_recovers_effect_without_knowing_the_confounder(orders):
    assert within_seller(orders, "negative").loc[LATE, "efecto"] == pytest.approx(0.5, abs=0.03)


def test_scenario_removes_only_the_affected_share():
    df = pd.DataFrame({"delay_group": [LATE] * 2 + [ON_TIME] * 8, "negative": [1, 1] + [0] * 8})
    effects = pd.DataFrame(
        {"efecto": [0.5], "ic95_bajo": [0.4], "ic95_alto": [0.6]}, index=[LATE]
    )
    result = scenario(df, effects, "negative", [LATE])
    assert result["hoy"] == pytest.approx(0.2)
    assert result["escenario"] == pytest.approx(0.1)
    assert (result["bajo"], result["alto"]) == pytest.approx((0.08, 0.12))


def test_small_groups_are_shrunk_and_not_flagged():
    sizes = {"pequeño": (3, 3), "malo": (200, 120)} | {f"n{i}": (100, 8 + i % 5) for i in range(40)}
    df = pd.DataFrame(
        [(g, i < neg) for g, (n, neg) in sizes.items() for i in range(n)],
        columns=["seller", "is_negative"],
    )
    ranking = rank_groups(df, "seller")
    assert ranking.index[0] == "malo" and ranking.loc["malo", "destaca"]
    assert ranking.loc["pequeño", "tasa_ajustada"] < 0.8 and not ranking.loc["pequeño", "destaca"]


def weeks(rates, total=1000):
    index = pd.date_range("2018-01-01", periods=len(rates), freq="7D")
    out = pd.DataFrame({"casos": [int(r * total) for r in rates], "total": total}, index=index)
    return out.assign(tasa=out["casos"] / out["total"])


def test_spike_is_detected_without_using_the_future():
    rates = [0.10, 0.11, 0.09, 0.10, 0.10, 0.11, 0.09, 0.10, 0.20, 0.10]
    result = detect_spikes(weeks(rates))
    assert result["alerta"].tolist() == [False] * 8 + [True, False]
    cut = detect_spikes(weeks(rates[:9]))
    pd.testing.assert_series_equal(result["z"][:9], cut["z"], check_freq=False)


def test_noise_with_few_reviews_is_not_an_alert():
    assert not detect_spikes(weeks([0.1] * 8 + [0.4], total=50))["alerta"].any()


def test_weekly_rate_keeps_empty_weeks():
    dates = pd.Series(pd.to_datetime(["2018-01-01", "2018-01-07", "2018-01-15"]))
    out = weekly_rate(dates, pd.Series([True, False, True]))
    assert out["total"].tolist() == [2, 0, 1]
    assert out["tasa"].isna().tolist() == [False, True, False]


def test_rank_problems_counts_each_topic_and_weights_severity():
    reviews = pd.DataFrame({
        "topics": [["demora", "atencion"], ["demora"], ["no_recibido"], []],
        "severity": [1, 1, 3, 0],
        "review_creation_date": pd.to_datetime(["2018-01-01", "2018-05-01", "2018-05-02", "2018-01-02"]),
    })
    ranking = rank_problems(reviews)
    assert ranking.loc["demora", "quejas"] == 2 and ranking.loc["demora", "cuota"] == 0.5
    assert ranking.index[0] == "no_recibido"  # menos quejas, pero más graves
    assert len(explode_topics(reviews)) == 4
