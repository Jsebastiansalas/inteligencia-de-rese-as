import duckdb
import pandas as pd
import pytest

from src.risk.orders import label_orders, load_orders


def order(name, delivered, status="delivered"):
    return {
        "order_id": name, "status": status, "dia": pd.Timestamp("2018-01-01"), "transportista": pd.NaT, "prometida": pd.Timestamp("2018-01-10"),
        "entregada": pd.Timestamp(delivered) if delivered else pd.NaT, "seller_id": "s1",
    }


def test_failure_starts_on_the_eighth_day():
    df = label_orders(pd.DataFrame([
        order("siete", "2018-01-17"), order("ocho", "2018-01-18"), order("nunca", None, "shipped"),
    ])).set_index("order_id")
    assert df["fallo"].to_dict() == {"siete": False, "ocho": True, "nunca": True}
    assert df["llego"].to_dict() == {"siete": True, "ocho": True, "nunca": False}
    assert df.loc["siete", "limite"] == pd.Timestamp("2018-01-17")


def test_excluded_orders():
    no_products = order("sin_productos", None, "created") | {"seller_id": None}
    df = label_orders(pd.DataFrame([
        order("bien", "2018-01-09"), order("cancelado", None, "canceled"),
        order("no_disponible", None, "unavailable"), order("sin_fecha", None), no_products,
    ]))
    assert list(df["order_id"]) == ["bien"]


def test_dispatched_on_review_day_is_not_known_yet():
    rows = [order("vispera", None, "shipped"), order("mismo_dia", None, "shipped"), order("llego", "2018-01-07")]
    df = pd.DataFrame(rows).assign(transportista=pd.to_datetime(["2018-01-07", "2018-01-08", "2018-01-05"]))
    df = label_orders(df).set_index("order_id")
    assert (df["revision"] == pd.Timestamp("2018-01-08")).all()
    assert df["sin_despachar"].to_dict() == {"vispera": False, "mismo_dia": True, "llego": False}
    assert df["entregado"].to_dict() == {"vispera": False, "mismo_dia": False, "llego": True}


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "test.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("""
            CREATE TABLE orders AS SELECT 'o1' order_id, 'c1' customer_id, 'delivered' order_status,
                TIMESTAMP '2018-01-01 23:30:00' order_purchase_timestamp,
                TIMESTAMP '2018-01-03 10:00:00' order_delivered_carrier_date,
                TIMESTAMP '2018-01-18 09:00:00' order_delivered_customer_date,
                TIMESTAMP '2018-01-10 00:00:00' order_estimated_delivery_date;
            CREATE TABLE customers AS SELECT 'c1' customer_id, '20000' customer_zip_code_prefix,
                'RJ' customer_state;
            CREATE TABLE sellers AS SELECT * FROM (VALUES ('s1', '01000', 'SP'), ('s2', '99999', 'RS'))
                t(seller_id, seller_zip_code_prefix, seller_state);
            CREATE TABLE products AS SELECT * FROM (VALUES
                ('p1', 'brinquedos', 500, 10, 10, 10), ('p2', NULL, NULL, 10, 10, 20))
                t(product_id, product_category_name, product_weight_g, product_length_cm,
                  product_height_cm, product_width_cm);
            CREATE TABLE category_translation AS SELECT 'brinquedos' product_category_name,
                'toys' product_category_name_english;
            CREATE TABLE order_items AS SELECT * FROM (VALUES
                ('o1', 2, 'p2', 's2', 30.0, 5.0, TIMESTAMP '2018-01-09 10:00:00'),
                ('o1', 1, 'p1', 's1', 50.0, 10.0, TIMESTAMP '2018-01-05 10:00:00'))
                t(order_id, order_item_id, product_id, seller_id, price, freight_value, shipping_limit_date);
            -- La última coordenada de cada código está mal registrada: la mediana la ignora
            CREATE TABLE geolocation AS SELECT * FROM (VALUES
                ('01000', -23.55, -46.63), ('01000', -23.55, -46.63), ('01000', 40.0, 10.0),
                ('20000', -22.91, -43.17), ('20000', -22.91, -43.17), ('20000', 40.0, 10.0))
                t(geolocation_zip_code_prefix, geolocation_lat, geolocation_lng);
        """)
    return path


def test_first_seller_counts(db_path):
    row = load_orders(db_path).iloc[0]
    assert (row["seller_id"], row["estado_vendedor"], row["estado"], row["categoria"]) == ("s1", "SP", "RJ", "toys")
    assert (row["precio"], row["flete"], row["productos"]) == (80, 15, 2)
    assert (row["peso"], row["volumen"]) == (500, 3000)  # el producto sin peso no borra el del otro
    assert row["dia"] == pd.Timestamp("2018-01-01") and row["entregada"] == pd.Timestamp("2018-01-18")
    assert row["fallo"] and row["llego"]
    assert row["limite_envio"] == pd.Timestamp("2018-01-05")


def test_distance_ignores_wrong_coordinates(db_path):
    assert load_orders(db_path)["distancia"].iloc[0] == pytest.approx(360, abs=10)  # São Paulo a Río


def test_unknown_postal_code_has_no_distance(db_path):
    with duckdb.connect(str(db_path)) as con:
        con.execute("DELETE FROM geolocation WHERE geolocation_zip_code_prefix = '20000'")
    df = load_orders(db_path)
    assert len(df) == 1 and df["distancia"].isna().all()
