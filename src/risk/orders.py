"""Una fila por pedido, con sus datos de compra, su estado a los 7 días y si la entrega falló.

Fallo: 7 días después de la fecha prometida, el cliente seguía sin el pedido. Incluye los que nunca
llegaron. Definiciones en specs/001-riesgo-de-retraso/spec.md, sección 4.
"""

from pathlib import Path

import duckdb
import pandas as pd

from src.config import DB_PATH

GRACE = pd.Timedelta(days=7)
REVIEW = pd.Timedelta(days=7)  # días entre la compra y la revisión
EXCLUDED = ["canceled", "unavailable"]

ORDERS_SQL = """
WITH places AS (
    -- La mediana ignora las coordenadas mal registradas
    SELECT geolocation_zip_code_prefix AS zip, radians(median(geolocation_lat)) AS lat,
        radians(median(geolocation_lng)) AS lng
    FROM geolocation GROUP BY 1
), basket AS (
    SELECT i.order_id, arg_min(i.seller_id, i.order_item_id) AS seller_id,
        arg_min(i.product_id, i.order_item_id) AS product_id,
        arg_min(i.shipping_limit_date, i.order_item_id)::DATE AS limite_envio,
        sum(i.price) AS precio, sum(i.freight_value) AS flete, count(*) AS productos,
        sum(p.product_weight_g) AS peso,
        sum(p.product_length_cm * p.product_height_cm * p.product_width_cm) AS volumen
    FROM order_items i LEFT JOIN products p USING (product_id)
    GROUP BY 1
)
SELECT o.order_id, o.order_status AS status,
    o.order_purchase_timestamp::DATE AS dia,
    o.order_estimated_delivery_date::DATE AS prometida,
    o.order_delivered_carrier_date::DATE AS transportista,
    o.order_delivered_customer_date::DATE AS entregada,
    b.seller_id, c.customer_state AS estado, s.seller_state AS estado_vendedor,
    coalesce(t.product_category_name_english, p.product_category_name) AS categoria,
    b.limite_envio, b.precio, b.flete, b.productos, b.peso, b.volumen,
    -- Distancia en línea recta, en km (haversine)
    2 * 6371 * asin(sqrt(pow(sin((cp.lat - sp.lat) / 2), 2)
        + cos(cp.lat) * cos(sp.lat) * pow(sin((cp.lng - sp.lng) / 2), 2))) AS distancia
FROM orders o
LEFT JOIN basket b USING (order_id)
LEFT JOIN customers c USING (customer_id)
LEFT JOIN sellers s ON s.seller_id = b.seller_id
LEFT JOIN products p ON p.product_id = b.product_id
LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
LEFT JOIN places cp ON cp.zip = c.customer_zip_code_prefix
LEFT JOIN places sp ON sp.zip = s.seller_zip_code_prefix
ORDER BY dia, o.order_id
"""


def label_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Deja los pedidos que cuentan, marca los fallos y su estado al empezar el día de revisión.

    `llego` separa los que llegaron tarde de los que nunca llegaron.
    """
    never = df["entregada"].isna()
    counts = (
        ~df["status"].isin(EXCLUDED)
        & ~(never & (df["status"] == "delivered"))  # falta la fecha: no se sabe si falló
        & df["prometida"].notna()
        & df["seller_id"].notna()
    )
    df = df[counts].reset_index(drop=True)
    df["limite"] = df["prometida"] + GRACE
    df["llego"] = df["entregada"].notna()
    df["fallo"] = ~df["llego"] | (df["entregada"] > df["limite"])
    df["revision"] = df["dia"] + REVIEW
    df["sin_despachar"] = df["transportista"].isna() | (df["transportista"] >= df["revision"])
    df["entregado"] = df["entregada"] < df["revision"]
    return df


def load_orders(db_path: Path = DB_PATH) -> pd.DataFrame:
    with duckdb.connect(str(db_path), read_only=True) as con:
        return label_orders(con.sql(ORDERS_SQL).df())
