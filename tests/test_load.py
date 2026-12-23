"""Prueba la carga con CSV mínimos falsos (no necesita el dataset real)."""

import duckdb
import pytest

from src.config import OLIST_FILES
from src.data.load import load_olist

FAKE_CSVS = {
    "customers": "customer_id,customer_unique_id,customer_zip_code_prefix,customer_city,customer_state\n"
    "c1,u1,01000,sao paulo,SP\n",
    "orders": "order_id,customer_id,order_status,order_purchase_timestamp,order_approved_at,"
    "order_delivered_carrier_date,order_delivered_customer_date,order_estimated_delivery_date\n"
    "o1,c1,delivered,2018-01-01 10:00:00,2018-01-01 11:00:00,2018-01-02 10:00:00,"
    "2018-01-15 10:00:00,2018-01-10 00:00:00\n",
    "order_items": "order_id,order_item_id,product_id,seller_id,shipping_limit_date,price,freight_value\n"
    "o1,1,p1,s1,2018-01-03 10:00:00,50.0,10.0\n",
    "order_payments": "order_id,payment_sequential,payment_type,payment_installments,payment_value\n"
    "o1,1,credit_card,1,60.0\n",
    "order_reviews": "review_id,order_id,review_score,review_comment_title,review_comment_message,"
    "review_creation_date,review_answer_timestamp\n"
    'r1,o1,1,,"Chegou atrasado,\nmuito ruim",2018-01-16 00:00:00,2018-01-17 00:00:00\n',
    "products": "product_id,product_category_name,product_name_lenght,product_description_lenght,"
    "product_photos_qty,product_weight_g,product_length_cm,product_height_cm,product_width_cm\n"
    "p1,beleza_saude,10,100,1,500,20,10,10\n",
    "sellers": "seller_id,seller_zip_code_prefix,seller_city,seller_state\ns1,13000,campinas,SP\n",
    "category_translation": "product_category_name,product_category_name_english\n"
    "beleza_saude,health_beauty\n",
    "geolocation": "geolocation_zip_code_prefix,geolocation_lat,geolocation_lng,geolocation_city,"
    "geolocation_state\n01000,-23.5,-46.6,sao paulo,SP\n",
}


@pytest.fixture
def raw_dir(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    for table, content in FAKE_CSVS.items():
        # newline="\n" evita que Windows convierta los saltos de línea en \r\n
        (raw / OLIST_FILES[table]).write_text(content, encoding="utf-8", newline="\n")
    return raw


def test_load_creates_tables_and_enriched_view(raw_dir, tmp_path):
    db_path = tmp_path / "test.duckdb"
    counts = load_olist(raw_dir, db_path)

    assert counts["order_reviews"] == 1
    assert counts["reviews_enriched"] == 1
    assert counts["geolocation"] == 1

    with duckdb.connect(str(db_path)) as con:
        row = con.execute(
            "SELECT review_comment_message, delay_days, customer_state, product_category "
            "FROM reviews_enriched"
        ).fetchone()
    message, delay_days, state, category = row
    assert message == "Chegou atrasado,\nmuito ruim"  # coma y salto de línea dentro del texto
    assert delay_days == 5  # entregado el 15, prometido el 10
    assert state == "SP"
    assert category == "health_beauty"


def test_load_fails_clearly_when_files_missing(tmp_path):
    with pytest.raises(FileNotFoundError, match="Faltan archivos"):
        load_olist(tmp_path, tmp_path / "x.duckdb")
