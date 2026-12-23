"""Cuánto influye la demora en la nota, comparando pedidos parecidos.

Es una estimación con datos observados, no un experimento: descuenta las diferencias que se
pueden medir (categoría, estado, mes, precio, flete y vendedor), no las que no se registran.
"""

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from src.config import DB_PATH, REVIEWS_CLEAN_PATH

ON_TIME = "A tiempo"
CONTROLS = "C(category) + C(customer_state) + C(month) + log_price + log_freight"
MIN_CATEGORY = 200  # las categorías con menos reseñas se juntan en una


def load_delivered() -> pd.DataFrame:
    """Reseñas de pedidos con entrega registrada, con las variables de control."""
    df = pd.read_parquet(REVIEWS_CLEAN_PATH)
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        orders = con.sql(
            "SELECT order_id, sum(price) AS price, sum(freight_value) AS freight "
            "FROM order_items GROUP BY order_id"
        ).df()
    df = df[df["delay_days"].notna()].merge(orders, on="order_id")
    return add_controls(df)


def add_controls(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    category = df["product_category"].fillna("sin_categoria")
    counts = category.map(category.value_counts())
    df["category"] = category.where(counts >= MIN_CATEGORY, "otras")
    df["month"] = df["order_purchase_timestamp"].dt.to_period("M").astype(str)
    df["log_price"] = np.log1p(df["price"])
    df["log_freight"] = np.log1p(df["freight"])
    df["negative"] = df["is_negative"].astype(int)
    df["delay_group"] = df["delay_group"].astype(str)
    return df


def delay_effects(df: pd.DataFrame, outcome: str, controls: str | None = CONTROLS) -> pd.DataFrame:
    """Diferencia de `outcome` frente a los pedidos a tiempo, por grupo de demora.

    El intervalo tiene en cuenta que las reseñas de un mismo vendedor se parecen entre sí.
    """
    formula = f"{outcome} ~ C(delay_group, Treatment('{ON_TIME}'))"
    if controls:
        formula += f" + {controls}"
    clusters = pd.factorize(df["seller_id"])[0]
    fit = smf.ols(formula, df).fit(cov_type="cluster", cov_kwds={"groups": clusters})
    rows = fit.params.index.str.startswith("C(delay_group")
    out = pd.concat([fit.params, fit.conf_int()], axis=1)[rows]
    out.columns = ["efecto", "ic95_bajo", "ic95_alto"]
    out.index = out.index.str.extract(r"\[T\.(.+)\]$")[0].rename("delay_group")
    return out


def within_seller(df: pd.DataFrame, outcome: str) -> pd.DataFrame:
    """Igual que `delay_effects`, pero comparando solo pedidos del mismo vendedor."""
    df = df[df.groupby("seller_id")["seller_id"].transform("size") > 1].copy()
    groups = [g for g in df["delay_group"].unique() if g != ON_TIME]
    columns = []
    for i, group in enumerate(groups):
        df[f"d{i}"] = (df["delay_group"] == group).astype(float)
        columns.append(f"d{i}")
    months = pd.get_dummies(df["month"], drop_first=True, dtype=float)
    months.columns = [f"m{i}" for i in range(months.shape[1])]
    df = df.join(months)
    controls = ["log_price", "log_freight", *months.columns]
    columns += [outcome, *controls]
    means = df.groupby("seller_id")[columns].transform("mean")
    df[columns] = df[columns] - means
    formula = f"{outcome} ~ {' + '.join(columns[: len(groups)] + controls)}"
    fit = smf.ols(formula, df).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(df["seller_id"])[0]}
    )
    out = pd.concat([fit.params, fit.conf_int()], axis=1).loc[columns[: len(groups)]]
    out.columns = ["efecto", "ic95_bajo", "ic95_alto"]
    out.index = pd.Index(groups, name="delay_group")
    return out


def scenario(df: pd.DataFrame, effects: pd.DataFrame, outcome: str, groups: list[str]) -> dict:
    """Media de `outcome` hoy y si los pedidos de `groups` hubieran llegado a tiempo."""
    share = df["delay_group"].value_counts(normalize=True)
    current = df[outcome].mean()
    change = {
        column: -sum(share.get(g, 0) * effects.loc[g, column] for g in groups)
        for column in ["efecto", "ic95_bajo", "ic95_alto"]
    }
    low, high = sorted([current + change["ic95_bajo"], current + change["ic95_alto"]])
    return {"hoy": current, "escenario": current + change["efecto"], "bajo": low, "alto": high,
            "pedidos_afectados": sum(share.get(g, 0) for g in groups)}

