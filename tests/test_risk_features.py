import numpy as np
import pandas as pd
import pytest

from src.risk.features import CATEGORICAL, NUMERIC, build_features, failure_rate, seller_queue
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
        changed = rewrite_from(orders, order["revision"], order["order_id"])
        assert changed["fallo"].sum() != orders["fallo"].sum()  # el cambio es real
        after = build_features(changed).set_index(changed["order_id"])
        pd.testing.assert_series_equal(before.loc[order["order_id"]], after.loc[order["order_id"]])


def test_purchase_rule_ignores_the_week_after():
    orders = fake_orders()
    before = build_features(orders).set_index(orders["order_id"])
    order = orders.loc[2000]
    changed = rewrite_from(orders, order["dia"], order["order_id"])
    after = build_features(changed).set_index(changed["order_id"])
    name = order["order_id"]
    assert before.loc[name, "fallos_ruta_compra"] == after.loc[name, "fallos_ruta_compra"]
    assert before.loc[name, "fallos_ruta"] != before.loc[name, "fallos_ruta_compra"]  # la revisión sabe más


def test_seller_queue_counts_only_undispatched_orders():
    orders = simple([("2018-01-01", "2018-02-01", "2018-01-25", "a")] * 4)
    orders["transportista"] = pd.to_datetime(["2018-01-03", "2018-01-07", "2018-01-08", "2018-01-20"])
    queue = seller_queue(orders, orders["revision"], weight=0)
    assert queue.tolist() == [0.5] * 4  # el que salió el mismo día de la revisión aún cuenta


def test_order_status_on_review_day():
    orders = simple([("2018-01-01", "2018-02-01", "2018-01-25", "a")] * 3)
    orders = label_orders(orders.assign(
        transportista=pd.to_datetime(["2018-01-03", None, None]),
        limite_envio=pd.to_datetime(["2018-01-02", "2018-01-04", "2018-01-10"]),
    ))
    features = build_features(orders.assign(
        estado="SP", estado_vendedor="SP", categoria="toys", precio=1, flete=1, productos=1, peso=1, volumen=1,
        distancia=1,
    ))
    assert features["sin_despachar"].tolist() == [0, 1, 1]
    assert features["dias_vencidos"].tolist() == [0, 3, 0]  # al empezar el día 8 se conocía hasta el 7
    assert features["dias_despachado"].tolist() == [5, 0, 0]


def test_yesterday_does_change_features():
    orders = fake_orders()
    day = orders.loc[2000, "revision"]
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
    return label_orders(df.assign(status="delivered", transportista=df["dia"]))


def test_result_counts_only_after_its_limit():
    orders = simple([
        ("2018-01-01", "2018-01-05", "2018-01-02", "a"),  # llegó pronto; límite: 12 de enero
        ("2018-01-01", "2018-01-04", "2018-01-30", "a"),  # falló; límite: 11 de enero
        ("2018-01-11", "2018-02-01", "2018-01-20", "a"),
        ("2018-01-12", "2018-02-01", "2018-01-20", "a"),
        ("2018-01-13", "2018-02-01", "2018-01-20", "a"),
    ])
    rate = failure_rate(orders, [], orders["dia"])
    assert np.isnan(rate[2])  # el día 11 aún no se sabía nada
    assert rate[3] == 1  # el 12 solo se conocía el fallo
    assert rate[4] == 0.5


def test_new_seller_gets_national_rate():
    orders = simple([
        ("2018-01-01", "2018-01-04", "2018-01-30", "a"), ("2018-01-01", "2018-01-04", "2018-01-03", "a"),
        ("2018-01-20", "2018-02-01", "2018-01-25", "a"), ("2018-01-20", "2018-02-01", "2018-01-25", "nuevo"),
    ])
    assert failure_rate(orders, ["seller_id"], orders["dia"])[3] == 0.5


def test_few_orders_stay_close_to_the_national_rate():
    rows = [("2018-01-01", "2018-01-04", "2018-01-03", "bueno")] * 99 + [("2018-01-01", "2018-01-04", "2018-01-30", "malo")]
    orders = simple([*rows, ("2018-01-20", "2018-02-01", "2018-01-25", "malo")])
    assert failure_rate(orders, ["seller_id"], orders["dia"])[100] == pytest.approx((1 + 50 * 0.01) / 51)


def test_features_have_the_declared_columns():
    orders = fake_orders(200)
    features = build_features(orders)
    assert list(features) == [*NUMERIC, *CATEGORICAL, "fallos_ruta_compra"] and features.index.equals(orders.index)
