"""Lo que se sabía de cada pedido al empezar su día de revisión.

Cada historial mira una ventana que termina el día anterior (a `now`) y usa la fecha en que el dato se supo,
no la de compra. El resultado de un pedido se conoce en su `limite`, haya fallado o no: los éxitos
llegan antes, y contarlos al llegar haría parecer que todo va mejor.
"""

import pandas as pd

from src.risk.orders import REVIEW

DAY = pd.Timedelta(days=1)
HISTORY = 90  # días de historial
RECENT = 14  # días en los que se mira el atraso vigente
QUEUE = 30  # antigüedad máxima de los pedidos en la cola del vendedor
WEIGHT = 50  # pedidos que pesa la media nacional en cada tasa
ROUTE = ["estado_vendedor", "estado"]

NUMERIC = [
    "plazo", "precio", "flete", "productos", "peso", "volumen", "distancia", "mismo_estado",
    "fallos_nacional", "fallos_estado", "fallos_ruta", "fallos_vendedor", "fallos_categoria",
    "atraso_nacional", "atraso_estado", "atraso_ruta",
    "vendedor_7d", "vendedor_90d", "vendedor_despacho", "margen",
    "sin_despachar", "dias_vencidos", "dias_despachado", "cola_vendedor",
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


def _window(
    orders: pd.DataFrame, keys: list[str], now: pd.Series, when: pd.Series, value: pd.Series, days: int
) -> pd.Series:
    """Suma de `value` por lo ocurrido en los `days` días anteriores a `now`."""
    group, yesterday = _group(orders, keys), now - DAY
    before = yesterday - pd.Timedelta(days=days)
    return _total_until(group, yesterday, when, value) - _total_until(group, before, when, value)


def _known_mean(
    orders: pd.DataFrame, keys: list[str], now: pd.Series, when: pd.Series, value: pd.Series,
    days: int = HISTORY, weight: int = WEIGHT,
) -> pd.Series:
    """Media de `value`; con pocos datos se acerca a la nacional."""
    value = value.astype(float)
    when = when.where(value.notna())
    one = pd.Series(1.0, index=orders.index)
    total = _window(orders, [], now, when, one, days)
    national = _window(orders, [], now, when, value, days) / total.where(total > 0)
    if not keys:
        return national
    count = _window(orders, keys, now, when, one, days)
    return (_window(orders, keys, now, when, value, days) + weight * national) / (count + weight)


def failure_rate(
    orders: pd.DataFrame, keys: list[str], now: pd.Series, days: int = HISTORY, weight: int = WEIGHT
) -> pd.Series:
    """Tasa de fallos ya conocidos del grupo de cada pedido."""
    return _known_mean(orders, keys, now, orders["limite"], orders["fallo"], days, weight)


def _still_waiting(
    orders: pd.DataFrame, keys: list[str], now: pd.Series, enters: pd.Series, days: int, solved: pd.Series, weight: int
) -> pd.Series:
    """De los pedidos que entraron en una ventana de `days` días, qué parte seguía ayer sin resolverse.

    Un pedido entra en `enters`, deja de esperar al día siguiente de `solved` y sale al terminar la
    ventana.
    """
    leaves = enters + pd.Timedelta(days=days)
    stops = (solved + DAY).fillna(leaves).clip(upper=leaves).clip(lower=enters)
    one = pd.Series(1.0, index=orders.index)

    def active(keys: list[str], end: pd.Series) -> pd.Series:
        group = _group(orders, keys)
        return _total_until(group, now, enters, one) - _total_until(group, now, end, one)

    total = active([], leaves)
    national = active([], stops) / total.where(total > 0)
    if not keys:
        return national
    return (active(keys, stops) + weight * national) / (active(keys, leaves) + weight)


def overdue_share(orders: pd.DataFrame, keys: list[str], now: pd.Series) -> pd.Series:
    """De los pedidos prometidos en los últimos 14 días, qué parte seguía ayer sin llegar."""
    return _still_waiting(orders, keys, now, orders["prometida"] + DAY, RECENT, orders["entregada"], WEIGHT)


def seller_queue(orders: pd.DataFrame, now: pd.Series, weight: int = WEIGHT) -> pd.Series:
    """De los pedidos del vendedor con 7 a 30 días, qué parte seguía ayer sin despachar."""
    days = QUEUE - REVIEW.days + 1
    return _still_waiting(orders, ["seller_id"], now, orders["dia"] + REVIEW, days, orders["transportista"], weight)


def build_features(orders: pd.DataFrame) -> pd.DataFrame:
    seller, one, now = ["seller_id"], pd.Series(1.0, index=orders.index), orders["revision"]
    waiting = orders["sin_despachar"]
    dispatch = (orders["transportista"] - orders["dia"]).dt.days.clip(lower=0)
    transit = (orders["entregada"] - orders["transportista"]).dt.days.clip(lower=0)
    out = pd.DataFrame({
        "plazo": (orders["prometida"] - orders["dia"]).dt.days.astype(float),
        **{c: orders[c].astype(float) for c in ["precio", "flete", "productos", "peso", "volumen", "distancia"]},
        "mismo_estado": (orders["estado"] == orders["estado_vendedor"]).astype(float),
        "fallos_nacional": failure_rate(orders, [], now),
        "fallos_estado": failure_rate(orders, ["estado"], now),
        "fallos_ruta": failure_rate(orders, ROUTE, now),
        "fallos_vendedor": failure_rate(orders, seller, now),
        "fallos_categoria": failure_rate(orders, ["categoria"], now),
        "atraso_nacional": overdue_share(orders, [], now),
        "atraso_estado": overdue_share(orders, ["estado"], now),
        "atraso_ruta": overdue_share(orders, ROUTE, now),
        "vendedor_7d": _window(orders, seller, now, orders["dia"], one, 7),
        "vendedor_90d": _window(orders, seller, now, orders["dia"], one, HISTORY),
        "vendedor_despacho": _known_mean(orders, seller, now, orders["transportista"], dispatch),
        # Días que sobrarían si el pedido saliera hoy y tardara lo normal en su ruta
        "margen": (orders["prometida"] - now).dt.days - _known_mean(orders, ROUTE, now, orders["entregada"], transit),
        "sin_despachar": waiting.astype(float),
        "dias_vencidos": (now - DAY - orders["limite_envio"]).dt.days.clip(lower=0).where(waiting, 0).astype(float),
        "dias_despachado": (now - orders["transportista"]).dt.days.where(~waiting, 0).astype(float),
        "cola_vendedor": seller_queue(orders, now),
        "dia_semana": orders["dia"].dt.day_of_week.astype(str),
        "estado": orders["estado"].astype(str),
        "categoria": orders["categoria"].fillna("sin_categoria").astype(str),
        # Solo para la regla que decide el día de la compra
        "fallos_ruta_compra": failure_rate(orders, ROUTE, orders["dia"]),
    }, index=orders.index)
    return out[[*NUMERIC, *CATEGORICAL, "fallos_ruta_compra"]]
