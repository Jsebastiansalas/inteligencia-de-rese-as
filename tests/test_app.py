import os
import re
from pathlib import Path

import pandas as pd
import pytest

testing = pytest.importorskip("streamlit.testing.v1")

from app import common
from app.common import number
from src.config import ROOT
from src.insights.export import build_cube, build_examples, build_sellers

DASHBOARD = str(ROOT / "app" / "dashboard.py")


@pytest.mark.parametrize("view", ["summary", "problems", "explorer", "delivery", "sellers", "alerts", "demo", "quality"])
def test_pages_load_without_errors(view):
    app = testing.AppTest.from_file(DASHBOARD, default_timeout=60).run()
    if view != "summary":
        app.switch_page(str(Path("views") / f"{view}.py")).run()
    assert not app.exception
    assert app.title[0].value


def what_if(app):
    result = next(c.proto.json for c in app.get("bidi_component") if "<strong>" in c.proto.json)
    return re.search(r"<strong>(.*?)</strong>", result)[1]


def test_what_if_starts_from_current_rate():
    app = testing.AppTest.from_file(DASHBOARD, default_timeout=60).run()
    for slider in app.slider:
        slider.set_value(0)
    app.run()
    assert not app.exception
    assert what_if(app) == "12,7 %"
    app.slider[0].set_value(100).run()
    assert what_if(app) == "10,8 %"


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
    assert len(cube) == 3 and cube["reseñas"].sum() == 3 and cube["malas"].sum() == 1
    assert cube["suma_notas"].sum() == 10
    assert "text" not in cube and "sin categoría" in set(cube["categoria"])


def test_months_follow_the_calendar_and_not_the_start_of_the_week():
    reviews = pd.DataFrame({
        "review_creation_date": pd.to_datetime(["2018-02-28", "2018-03-01"]),  # la misma semana
        "customer_state": "SP", "product_category": "toys", "delay_group": "A tiempo",
        "is_negative": [False, True], "review_score": [5, 1],
    })
    cube = build_cube(reviews)
    assert cube["semana"].nunique() == 1
    assert cube.groupby(cube["fecha"].dt.month)["malas"].sum().to_dict() == {2: 0, 3: 1}


def test_published_cube_reaches_the_last_day_of_the_data():
    cube = pd.read_parquet(ROOT / "app" / "data" / "cube.parquet")
    assert cube["fecha"].max() == pd.Timestamp("2018-08-31")
    assert (cube["fecha"] - cube["semana"]).dt.days.between(0, 6).all()


def test_worst_streaks_are_separate_rises():
    months = pd.date_range("2018-01-01", periods=7, freq="MS")
    rate = pd.Series([0.10, 0.18, 0.12, 0.23, 0.19, 0.10, 0.11], index=months)
    # mayo (0,19) es peor que febrero (0,18), pero es la bajada de la misma racha
    assert common.worst_streaks(rate).index.month.tolist() == [4, 2]


def test_late_share_ignores_orders_without_delivery():
    reviews = pd.DataFrame({
        "seller_id": "s", "seller_state": "SP", "is_negative": [True, False, False, False],
        "delay_group": ["Más de 7 días tarde", "A tiempo", "Sin entrega registrada", "Sin entrega registrada"],
    })
    assert build_sellers(reviews, min_reviews=1)["tasa_tarde"].tolist() == [0.5]


def test_zero_is_never_shown_as_negative():
    assert number(-0.0, 1) == number(-0.04, 1) == "0,0"
    assert number(-1234.5, 1) == "-1.234,5"


def test_chosen_problems_survive_a_filter_change():
    app = testing.AppTest.from_file(DASHBOARD, default_timeout=60).run()
    app.switch_page("views/problems.py").run()
    app.multiselect[2].set_value(["Mala calidad"]).run()
    app.multiselect[0].set_value(["SP"]).run()
    assert not app.exception and app.multiselect[2].value == ["Mala calidad"]


def test_problems_page_filters():
    app = testing.AppTest.from_file(DASHBOARD, default_timeout=60).run()
    app.switch_page("views/problems.py").run()
    assert app.metric[0].value == "No recibido"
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


def test_explorer_changes_page_and_escapes_customer_text(monkeypatch):
    examples = pd.read_parquet(ROOT / "app" / "data" / "examples.parquet")
    examples["text"] = examples["summary_es"] = "<script>alert(1)</script>"
    real = common.load
    monkeypatch.setattr(common, "load", lambda name: examples if name == "examples" else real(name))
    app = testing.AppTest.from_file(DASHBOARD, default_timeout=60).run()
    app.switch_page("views/explorer.py").run()
    app.number_input[0].set_value(2).run()
    assert not app.exception and "página 2 de" in app.caption[1].value
    cards = next(h.proto.body for h in app.get("html") if "review" in h.proto.body and "<article" in h.proto.body)
    assert "&lt;script&gt;" in cards and "<script" not in cards


def test_load_notices_when_the_file_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "APP_DATA_DIR", tmp_path)
    path = tmp_path / "cube.parquet"
    pd.DataFrame({"n": [1]}).to_parquet(path)
    assert common.load("cube")["n"].tolist() == [1]
    before = path.stat().st_mtime_ns
    pd.DataFrame({"n": [2]}).to_parquet(path)
    os.utime(path, ns=(before + 10**9, before + 10**9))  # sin depender de la precisión del reloj del disco
    assert common.load("cube")["n"].tolist() == [2]
