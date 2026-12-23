"""Simula el paso del tiempo: cada mes se entrena con el pasado y se predice ese mes."""

import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, OrdinalEncoder, StandardScaler

from src.config import SEED
from src.risk.features import CATEGORICAL, NUMERIC

START = pd.Timestamp("2017-01-01")  # antes casi no hay pedidos
MIN_CATEGORY = 200  # las categorías con menos pedidos se juntan en una
DELIVERED = -1.0  # puntaje de los que ya llegaron: van al final
SKEWED = ["precio", "flete", "peso", "volumen", "distancia"]

PURCHASE_RULE = "regla_compra"  # decide el día de la compra, sin saber qué pasó después
REVIEW_RULES = ["regla_ruta", "regla_vendedor", "regla_plazo"]
RULES = [PURCHASE_RULE, *REVIEW_RULES]


def training_rows(orders: pd.DataFrame, month: pd.Timestamp) -> pd.Series:
    """Pedidos cuyo resultado ya se conocía al empezar el mes."""
    return (orders["limite"] < month) & (orders["dia"] >= START)


def rule_scores(orders: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
    """Puntaje de cada regla: más alto, antes se atiende.

    Las tasas van de 0 a 1, así que sumar un entero pone delante los pedidos sin despachar.
    """
    waiting, route = orders["sin_despachar"].astype(int), features["fallos_ruta"]
    scores = pd.DataFrame({
        "regla_ruta": waiting + route,
        "regla_vendedor": waiting + features["fallos_vendedor"],
        "regla_plazo": waiting * (1 + features["dias_vencidos"]) + route,
    }).mask(orders["entregado"], DELIVERED)
    return scores.assign(regla_compra=features["fallos_ruta_compra"])[RULES]


def make_model(name: str) -> Pipeline:
    if name == "logistica":
        def scaled(*steps):
            return make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), *steps, StandardScaler())

        prepare = make_column_transformer(
            (scaled(FunctionTransformer(np.log1p)), SKEWED),
            (scaled(), [c for c in NUMERIC if c not in SKEWED]),
            (OneHotEncoder(min_frequency=MIN_CATEGORY, handle_unknown="infrequent_if_exist"), CATEGORICAL),
        )
        return make_pipeline(prepare, LogisticRegression(C=0.1, max_iter=2000))
    if name == "arboles":
        prepare = make_column_transformer(
            (OrdinalEncoder(min_frequency=MIN_CATEGORY, handle_unknown="use_encoded_value", unknown_value=np.nan),
             CATEGORICAL),
            ("passthrough", NUMERIC),
        )
        return make_pipeline(prepare, HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=100, early_stopping=False,
            categorical_features=list(range(len(CATEGORICAL))), random_state=SEED,
        ))
    raise ValueError(f"No existe el modelo {name!r}")


def backtest(orders: pd.DataFrame, features: pd.DataFrame, months: list[pd.Timestamp], model: str) -> pd.DataFrame:
    """Riesgo de cada pedido comprado en `months` según el modelo y las reglas."""
    rules, parts = rule_scores(orders, features), []
    for month in months:
        past = training_rows(orders, month) & ~orders["entregado"]
        rows = orders["dia"].between(month, month + pd.offsets.MonthEnd(0))
        fitted = make_model(model).fit(features[past], orders.loc[past, "fallo"])
        part = orders.loc[rows, ["order_id", "dia", "fallo", "llego"]]
        risk = pd.Series(fitted.predict_proba(features[rows])[:, 1], index=part.index)
        parts.append(part.assign(modelo=risk.mask(orders["entregado"], DELIVERED)).join(rules))
    return pd.concat(parts, ignore_index=True)
