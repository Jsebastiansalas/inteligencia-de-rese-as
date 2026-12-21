"""Carga los CSV de Olist a una base DuckDB y crea la vista `reviews_enriched`.

Uso:
    python -m src.data.load
"""

from pathlib import Path

import duckdb

from src.config import DB_PATH, OLIST_FILES, RAW_DIR

# Una fila por reseña con su contexto operativo: entrega, región y categoría.
REVIEWS_ENRICHED_SQL = """
CREATE OR REPLACE VIEW reviews_enriched AS
WITH first_item AS (
    -- Producto y vendedor principal del pedido (el primer ítem)
    SELECT order_id, product_id, seller_id
    FROM order_items
    QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY order_item_id) = 1
)
SELECT
    r.review_id,
    r.order_id,
    r.review_score,
    r.review_comment_title,
    r.review_comment_message,
    r.review_creation_date,
    o.order_status,
    o.order_purchase_timestamp,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    -- Días de retraso respecto a la fecha prometida (negativo = llegó antes)
    date_diff('day', o.order_estimated_delivery_date::DATE,
              o.order_delivered_customer_date::DATE) AS delay_days,
    c.customer_state,
    fi.seller_id,
    s.seller_state,
    coalesce(t.product_category_name_english, p.product_category_name) AS product_category
FROM order_reviews r
JOIN orders o USING (order_id)
LEFT JOIN customers c USING (customer_id)
LEFT JOIN first_item fi USING (order_id)
LEFT JOIN sellers s ON s.seller_id = fi.seller_id
LEFT JOIN products p ON p.product_id = fi.product_id
LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
"""


def load_olist(raw_dir: Path = RAW_DIR, db_path: Path = DB_PATH) -> dict[str, int]:
    """Crea una tabla por CSV y la vista enriquecida. Devuelve filas por tabla."""
    missing = [f for f in OLIST_FILES.values() if not (raw_dir / f).exists()]
    if missing:
        raise FileNotFoundError(
            f"Faltan archivos en {raw_dir}: {', '.join(missing)}\n"
            "Descarga el dataset de Kaggle (ver README) y descomprímelo ahí."
        )

    db_path.parent.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    with duckdb.connect(str(db_path)) as con:
        for table, filename in OLIST_FILES.items():
            path = (raw_dir / filename).as_posix()
            con.execute(
                f"CREATE OR REPLACE TABLE {table} AS "
                f"SELECT * FROM read_csv('{path}', header=true, quote='\"', escape='\"')"
            )
            counts[table] = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        con.execute(REVIEWS_ENRICHED_SQL)
        counts["reviews_enriched"] = con.execute(
            "SELECT count(*) FROM reviews_enriched"
        ).fetchone()[0]
    return counts


if __name__ == "__main__":
    for table, n in load_olist().items():
        print(f"{table:<22} {n:>8,} filas")
    print(f"\nBase creada en {DB_PATH}")
