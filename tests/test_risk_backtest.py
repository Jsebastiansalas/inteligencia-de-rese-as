import numpy as np
import pandas as pd
import pytest

from src.risk.backtest import RULES, backtest, rule_scores, training_rows
from src.risk.evaluate import attended
from src.risk.features import build_features
from tests.risk_data import fake_orders

MONTHS = [pd.Timestamp("2017-08-01"), pd.Timestamp("2017-09-01")]


@pytest.fixture(scope="module")
def data():
    orders = fake_orders(6000)
    orders.loc[orders.index[::50], ["peso", "volumen", "distancia"]] = np.nan
    return orders, build_features(orders)


def test_training_ends_before_the_month():
    orders = pd.DataFrame({
        "dia": pd.to_datetime(["2018-02-01", "2018-02-01", "2016-10-01"]),
        "limite": pd.to_datetime(["2018-02-28", "2018-03-01", "2016-12-01"]),
    })
    assert training_rows(orders, pd.Timestamp("2018-03-01")).tolist() == [True, False, False]


@pytest.mark.parametrize("model", ["logistica", "arboles"])
def test_model_learns_and_scores_every_order(data, model):
    orders, features = data
    pred = backtest(orders, features, MONTHS, model)
    expected = orders[orders["dia"].between("2017-08-01", "2017-09-30")]
    assert set(pred["order_id"]) == set(expected["order_id"])
    assert pred[["modelo", *RULES]].notna().all().all()  # también sin peso ni distancia
    top = pred.nlargest(len(pred) // 10, "modelo")
    assert top["fallo"].sum() > 0.35 * pred["fallo"].sum()  # al azar sería 0,10
    delivered = pred["order_id"].isin(orders.loc[orders["entregado"], "order_id"])
    assert delivered.any() and (pred.loc[delivered, "modelo"] < pred.loc[~delivered, "modelo"].min()).all()


def status(waiting, delivered, **columns):
    orders = pd.DataFrame({"sin_despachar": waiting, "entregado": delivered})
    zeros = {"fallos_ruta_compra": 0.0, "fallos_ruta": 0.0, "fallos_vendedor": 0.0, "dias_vencidos": 0.0}
    return orders, pd.DataFrame(zeros | columns, index=orders.index)


def test_rules_put_undispatched_orders_first():
    rates = [0.01, 0.9, 0.95]
    orders, features = status([True, False, False], [False, False, True], fallos_ruta=rates, fallos_vendedor=rates,
                              fallos_ruta_compra=rates)
    scores = rule_scores(orders, features)
    for rule in ["regla_ruta", "regla_vendedor", "regla_plazo"]:
        assert scores[rule].sort_values(ascending=False).index.tolist() == [0, 1, 2]
    # La regla de la compra no sabe qué se despachó ni qué llegó
    assert scores["regla_compra"].sort_values(ascending=False).index.tolist() == [2, 1, 0]


def test_overdue_rule_breaks_ties_with_the_route():
    orders, features = status([True] * 3, [False] * 3, dias_vencidos=[1.0, 2.0, 1.0], fallos_ruta=[0.1, 0.0, 0.2])
    assert rule_scores(orders, features)["regla_plazo"].sort_values(ascending=False).index.tolist() == [1, 2, 0]


def test_delivered_orders_go_last():
    orders, features = status([False] * 25, [True] * 5 + [False] * 20, fallos_ruta=[0.9] * 5 + [0.1] * 20)
    pred = rule_scores(orders, features).assign(dia=pd.Timestamp("2018-01-01"), order_id=[f"o{i:02d}" for i in range(25)])
    chosen = attended(pred, "regla_ruta", 10)
    assert chosen.sum() == 3 and not chosen[:5].any()


@pytest.mark.parametrize("model", ["logistica", "arboles"])
def test_same_seed_same_scores(data, model):
    orders, features = data
    first, second = (backtest(orders, features, MONTHS[:1], model) for _ in range(2))
    pd.testing.assert_frame_equal(first, second)
