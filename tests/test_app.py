from pathlib import Path

import pandas as pd
import pytest

testing = pytest.importorskip("streamlit.testing.v1")

from src.config import ROOT
from src.insights.export import build_cube, build_examples

DASHBOARD = str(ROOT / "app" / "dashboard.py")


@pytest.mark.parametrize("view", ["summary", "problems", "explorer", "delivery", "sellers", "alerts", "demo", "quality"])
def test_pages_load_without_errors(view):
    app = testing.AppTest.from_file(DASHBOARD, default_timeout=60).run()
    if view != "summary":
        app.switch_page(str(Path("views") / f"{view}.py")).run()
    assert not app.exception
    assert app.title[0].value


def test_what_if_starts_from_current_rate():
    app = testing.AppTest.from_file(DASHBOARD, default_timeout=60).run()
    for slider in app.slider:
        slider.set_value(0)
    app.run()
    assert not app.exception
    assert app.metric[4].value == "12,7 %"
    app.slider[0].set_value(100).run()
    assert app.metric[4].value == "10,8 %"


def test_delivery_filters_handle_too_few_reviews():
    app = testing.AppTest.from_file(DASHBOARD, default_timeout=60).run()
    app.switch_page("views/delivery.py").run()
    app.multiselect[0].set_value(["RR"]).run()
    assert not app.exception
    assert app.info


def test_cube_keeps_totals_and_has_no_review_text():
    reviews = pd.DataFrame({
        "review_creation_date": pd.to_datetime(["2018-01-01", "2018-01-07", "2018-01-08"]),
        "customer_state": "SP", "product_category": ["bed_bath", "bed_bath", None],
        "delay_group": "A tiempo", "is_negative": [True, False, False], "review_score": [1, 5, 4],
        "text": "privado",
    })
    cube = build_cube(reviews)
    assert len(cube) == 2 and cube["reseñas"].sum() == 3 and cube["malas"].sum() == 1
    assert cube["suma_notas"].sum() == 10
    assert "text" not in cube and "sin categoría" in set(cube["categoria"])


def test_problems_page_filters():
    app = testing.AppTest.from_file(DASHBOARD, default_timeout=60).run()
    app.switch_page("views/problems.py").run()
    assert app.metric[1].value == "No recibido"
    app.multiselect[0].set_value(["SP"]).run()
    assert not app.exception and len(app.metric) == 3
    app.multiselect[0].set_value(["RR"]).run()
    assert not app.exception and app.info


def test_exported_complaints_have_no_text_or_ids():
    complaints = pd.read_parquet(ROOT / "app" / "data" / "complaints.parquet")
    assert set(complaints) == {
        "semana", "estado", "categoria", "entrega", "topics", "severity", "peso"
    }


def test_explorer_search_and_filters():
    app = testing.AppTest.from_file(DASHBOARD, default_timeout=60).run()
    app.switch_page("views/explorer.py").run()
    total = app.caption[1].value
    app.text_input[0].set_value("ATENCION").run()  # sin tildes ni mayúsculas
    assert not app.exception and app.caption[1].value != total
    app.text_input[0].set_value("[no existe(").run()
    assert not app.exception and app.info


def test_examples_exclude_test_reviews_and_personal_data():
    texts = ["o produto não chegou ainda", "o produto não chegou ainda. Att. Milton",
             "o produto veio quebrado ontem", "o produto veio quebrado em casa"]
    sample = pd.DataFrame({
        "review_id": list("abcd"), "text": texts, "topics": [["no_recibido"]] * 2 + [["defectuoso"]] * 2,
        "severity": 3, "summary_es": "resumen", "review_score": 1, "customer_state": "SP",
        "review_creation_date": pd.Timestamp("2018-01-01"), "product_category": "toys",
        "delay_group": "A tiempo",
    })
    examples = build_examples(sample, pd.Series(texts * 5), exclude={"d"})
    assert examples["text"].tolist() == [texts[0], texts[2]]
    assert "review_id" not in examples
