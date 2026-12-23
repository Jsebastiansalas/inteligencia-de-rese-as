"""Lo que se sabía de cada pedido al cierre del día de la compra.

Cada historial mira una ventana que termina el día anterior y usa la fecha en que el dato se supo,
no la de compra. El resultado de un pedido se conoce en su `limite`, haya fallado o no: los éxitos
llegan antes, y contarlos al llegar haría parecer que todo va mejor.
"""

import pandas as pd

DAY = pd.Timedelta(days=1)
HISTORY = 90  # días de historial
RECENT = 14  # días en los que se mira el atraso vigente
WEIGHT = 50  # pedidos que pesa la media nacional en cada tasa
ROUTE = ["estado_vendedor", "estado"]

NUMERIC = [
    "plazo", "precio", "flete", "productos", "peso", "volumen", "distancia", "mismo_estado",
    "fallos_nacional", "fallos_estado", "fallos_ruta", "fallos_vendedor", "fallos_categoria",
    "atraso_nacional", "atraso_estado", "atraso_ruta",
    "vendedor_7d", "vendedor_90d", "vendedor_despacho", "margen",
]
CATEGORICAL = ["dia_semana", "estado", "categoria"]


def _group(orders: pd.DataFrame, keys: list[str]) -> pd.Series:
    if not keys:
        return pd.Series(0, index=orders.index)
    return orders.groupby(keys, dropna=False).ngroup()


def _total_until(group: pd.Series, day: pd.Series, when: pd.Series, value: pd.Series) -> pd.Series:
    """Suma de `value` en cada grupo, con lo ocurrido (`when`) hasta `day` incluido."""
    events = pd.DataFrame({"g": group, "when": when, "v": value}).dropna(subset=["when"])
    events = events.groupby(["g", "when"], as_index=False)["v"].sum().sort_values("when", kind="stable")
    events["v"] = events.groupby("g")["v"].cumsum()
    asked = pd.DataFrame({"g": group, "day": day, "i": range(len(day))}).sort_values("day", kind="stable")
    found = pd.merge_asof(asked, events, left_on="day", right_on="when", by="g").sort_values("i")
    return pd.Series(found["v"].fillna(0).to_numpy(), index=day.index)


def _window(orders: pd.DataFrame, keys: list[str], when: pd.Series, value: pd.Series, days: int) -> pd.Series:
    """Suma de `value` por lo ocurrido en los `days` días anteriores al de compra."""
    group, yesterday = _group(orders, keys), orders["dia"] - DAY
    before = yesterday - pd.Timedelta(days=days)
    return _total_until(group, yesterday, when, value) - _total_until(group, before, when, value)


def _known_mean(
    orders: pd.DataFrame, keys: list[str], when: pd.Series, value: pd.Series, days: int, weight: int
) -> pd.Series:
    """Media de `value`; con pocos datos se acerca a la nacional."""
    value = value.astype(float)
    one = pd.Series(1.0, index=orders.index)
    total = _window(orders, [], when, one, days)
    national = _window(orders, [], when, value, days) / total.where(total > 0)
    if not keys:
        return national
    count = _window(orders, keys, when, one, days)
    return (_window(orders, keys, when, value, days) + weight * national) / (count + weight)


def failure_rate(orders: pd.DataFrame, keys: list[str], days: int = HISTORY, weight: int = WEIGHT) -> pd.Series:
    """Tasa de fallos ya conocidos del grupo de cada pedido."""
    return _known_mean(orders, keys, orders["limite"], orders["fallo"], days, weight)


def overdue_share(orders: pd.DataFrame, keys: list[str], days: int = RECENT, weight: int = WEIGHT) -> pd.Series:
    """De los pedidos prometidos en los últimos `days` días, qué parte seguía ayer sin llegar.

    Un pedido entra al día siguiente de la fecha prometida y sale al terminar la ventana. Deja de
    estar atrasado al día siguiente de llegar.
    """
    enters = orders["prometida"] + DAY
    leaves = enters + pd.Timedelta(days=days)
    arrives = (orders["entregada"] + DAY).fillna(leaves).clip(upper=leaves).clip(lower=enters)
    one = pd.Series(1.0, index=orders.index)

    def active(keys: list[str], end: pd.Series) -> pd.Series:
        group = _group(orders, keys)
        return _total_until(group, orders["dia"], enters, one) - _total_until(group, orders["dia"], end, one)

    total = active([], leaves)
    national = active([], arrives) / total.where(total > 0)
    if not keys:
        return national
    return (active(keys, arrives) + weight * national) / (active(keys, leaves) + weight)


def build_features(orders: pd.DataFrame) -> pd.DataFrame:
    seller, one = ["seller_id"], pd.Series(1.0, index=orders.index)
    promised_days = (orders["prometida"] - orders["dia"]).dt.days.astype(float)
    dispatch = (orders["transportista"] - orders["dia"]).dt.days.clip(lower=0)
    delivery = (orders["entregada"] - orders["dia"]).dt.days
    out = pd.DataFrame({
        "plazo": promised_days,
        **{c: orders[c].astype(float) for c in ["precio", "flete", "productos", "peso", "volumen", "distancia"]},
        "mismo_estado": (orders["estado"] == orders["estado_vendedor"]).astype(float),
        "fallos_nacional": failure_rate(orders, []),
        "fallos_estado": failure_rate(orders, ["estado"]),
        "fallos_ruta": failure_rate(orders, ROUTE),
        "fallos_vendedor": failure_rate(orders, seller),
        "fallos_categoria": failure_rate(orders, ["categoria"]),
        "atraso_nacional": overdue_share(orders, []),
        "atraso_estado": overdue_share(orders, ["estado"]),
        "atraso_ruta": overdue_share(orders, ROUTE),
        "vendedor_7d": _window(orders, seller, orders["dia"], one, 7),
        "vendedor_90d": _window(orders, seller, orders["dia"], one, HISTORY),
        "vendedor_despacho": _known_mean(orders, seller, orders["transportista"], dispatch, HISTORY, WEIGHT),
        "margen": promised_days - _known_mean(orders, ROUTE, orders["entregada"], delivery, HISTORY, WEIGHT),
        "dia_semana": orders["dia"].dt.day_of_week.astype(str),
        "estado": orders["estado"].astype(str),
        "categoria": orders["categoria"].fillna("sin_categoria").astype(str),
    }, index=orders.index)
    return out[[*NUMERIC, *CATEGORICAL]]
