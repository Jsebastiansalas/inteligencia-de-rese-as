from pathlib import Path

import pandas as pd
import pytest

testing = pytest.importorskip("streamlit.testing.v1")

from src.config import ROOT
from src.insights.export import build_cube

DASHBOARD = str(ROOT / "app" / "dashboard.py")


@pytest.mark.parametrize("view", ["summary", "delivery", "sellers", "alerts"])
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
