"""Rutas y parámetros centrales del proyecto."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"
LABELED_DIR = DATA_DIR / "labeled"
FIGURES_DIR = ROOT / "reports" / "figures"
APP_DATA_DIR = ROOT / "app" / "data"  # agregados que sí se suben, para el dashboard

DB_PATH = INTERIM_DIR / "olist.duckdb"
REVIEWS_CLEAN_PATH = INTERIM_DIR / "reviews_clean.parquet"
BASELINE_PREDICTIONS_PATH = PROCESSED_DIR / "baseline_predictions.parquet"
BASELINE_CV_PATH = PROCESSED_DIR / "baseline_cv.csv"
TOPICS_PATH = PROCESSED_DIR / "complaint_topics.parquet"
TOPIC_SUMMARY_PATH = PROCESSED_DIR / "topic_summary.csv"
TOPIC_MAPPING_PATH = LABELED_DIR / "topic_mapping.csv"
GOLD_SAMPLE_PATH = LABELED_DIR / "gold_sample.csv"
GOLD_LABELS_PATH = LABELED_DIR / "gold_labels.csv"
GOLD_LABELS_ROUND1_PATH = LABELED_DIR / "gold_labels_round1.csv"  # con la guía anterior
# Repaso a ciegas de la evaluación: primeras respuestas y respuestas nuevas, por separado
GOLD_LABELS_FIRST_PASS_PATH = LABELED_DIR / "gold_labels_first_pass.csv"
GOLD_LABELS_REVIEW_PATH = LABELED_DIR / "gold_labels_review.csv"
LLM_DIR = PROCESSED_DIR / "llm"
RISK_DIR = PROCESSED_DIR / "risk"

EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
SEED = 42

# Nombre de la tabla en DuckDB -> archivo CSV de Olist en data/raw/
OLIST_FILES = {
    "customers": "olist_customers_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
    "geolocation": "olist_geolocation_dataset.csv",
}
