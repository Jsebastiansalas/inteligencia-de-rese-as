import numpy as np
import pandas as pd
import pytest

from src.risk.backtest import RULES, backtest, training_rows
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


@pytest.mark.parametrize("model", ["logistica", "arboles"])
def test_same_seed_same_scores(data, model):
    orders, features = data
    first, second = (backtest(orders, features, MONTHS[:1], model) for _ in range(2))
    pd.testing.assert_frame_equal(first, second)
