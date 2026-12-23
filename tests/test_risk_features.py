import numpy as np
import pandas as pd
import pytest

from src.risk.features import CATEGORICAL, NUMERIC, build_features, failure_rate
from src.risk.orders import label_orders
from tests.risk_data import days, fake_orders


def rewrite_from(orders, day, keep, seed=1):
    """Cambia todo lo que ocurre desde `day`, salvo los datos de compra del pedido `keep`."""
    rng = np.random.default_rng(seed)
    out = orders.copy()
    for column in ["transportista", "entregada"]:
        later = out[column].isna() | (out[column] >= day)
        new = pd.Series(day + days(rng.integers(0, 60, len(out))), index=out.index)
        out.loc[later, column] = new.mask(pd.Series(rng.random(len(out)) < 0.3, index=out.index))[later]
    out["status"] = np.where(out["entregada"].isna(), "shipped", "delivered")
    bought_later = (out["dia"] >= day) & (out["order_id"] != keep)
    out.loc[bought_later, "seller_id"] = "s0"
    out.loc[bought_later, ["precio", "distancia"]] = 1.0
    out = out[~(bought_later & (rng.random(len(out)) < 0.5))]
    return label_orders(out)


def test_future_does_not_change_features():
    orders = fake_orders()
    before = build_features(orders).set_index(orders["order_id"])
    for i in [900, 1500, 2100, 2900]:
        order = orders.loc[i]
        changed = rewrite_from(orders, order["dia"], order["order_id"])
        assert changed["fallo"].sum() != orders["fallo"].sum()  # el cambio es real
        after = build_features(changed).set_index(changed["order_id"])
        pd.testing.assert_series_equal(before.loc[order["order_id"]], after.loc[order["order_id"]])


def test_yesterday_does_change_features():
    orders = fake_orders()
    day = orders.loc[2000, "dia"]
    waiting = orders["prometida"].between(day - days(10), day - days(3)) & (orders["entregada"] < day)
    changed = orders.copy()
    changed.loc[waiting, "entregada"] = day - days(1)  # llegaron ayer, no antes
    before, after = build_features(orders).loc[2000], build_features(changed).loc[2000]
    assert after["atraso_nacional"] == before["atraso_nacional"]  # ayer ya habían llegado
    changed.loc[waiting, "entregada"] = day
    assert build_features(changed).loc[2000, "atraso_nacional"] > before["atraso_nacional"]
    assert after["margen"] != before["margen"]


def simple(rows):
    df = pd.DataFrame(rows, columns=["dia", "prometida", "entregada", "seller_id"])
    for column in ["dia", "prometida", "entregada"]:
        df[column] = pd.to_datetime(df[column])
    return label_orders(df.assign(status="delivered"))


def test_result_counts_only_after_its_limit():
    orders = simple([
        ("2018-01-01", "2018-01-05", "2018-01-02", "a"),  # llegó pronto; límite: 12 de enero
        ("2018-01-01", "2018-01-04", "2018-01-30", "a"),  # falló; límite: 11 de enero
        ("2018-01-11", "2018-02-01", "2018-01-20", "a"),
        ("2018-01-12", "2018-02-01", "2018-01-20", "a"),
        ("2018-01-13", "2018-02-01", "2018-01-20", "a"),
    ])
    rate = failure_rate(orders, [])
    assert np.isnan(rate[2])  # el día 11 aún no se sabía nada
    assert rate[3] == 1  # el 12 solo se conocía el fallo
    assert rate[4] == 0.5


def test_new_seller_gets_national_rate():
    orders = simple([
        ("2018-01-01", "2018-01-04", "2018-01-30", "a"), ("2018-01-01", "2018-01-04", "2018-01-03", "a"),
        ("2018-01-20", "2018-02-01", "2018-01-25", "a"), ("2018-01-20", "2018-02-01", "2018-01-25", "nuevo"),
    ])
    assert failure_rate(orders, ["seller_id"])[3] == 0.5


def test_few_orders_stay_close_to_the_national_rate():
    rows = [("2018-01-01", "2018-01-04", "2018-01-03", "bueno")] * 99 + [("2018-01-01", "2018-01-04", "2018-01-30", "malo")]
    orders = simple([*rows, ("2018-01-20", "2018-02-01", "2018-01-25", "malo")])
    assert failure_rate(orders, ["seller_id"])[100] == pytest.approx((1 + 50 * 0.01) / 51)


def test_features_have_the_declared_columns():
    orders = fake_orders(200)
    features = build_features(orders)
    assert list(features) == [*NUMERIC, *CATEGORICAL] and features.index.equals(orders.index)
