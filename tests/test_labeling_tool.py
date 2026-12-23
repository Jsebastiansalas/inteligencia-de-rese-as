import pandas as pd
import pytest

testing = pytest.importorskip("streamlit.testing.v1")

from src import config
from src.config import ROOT
from src.evaluate.labels import load_labels, save_label


@pytest.fixture
def paths(tmp_path, monkeypatch):
    names = ["GOLD_SAMPLE_PATH", "GOLD_LABELS_PATH", "GOLD_LABELS_ROUND1_PATH",
             "GOLD_LABELS_FIRST_PASS_PATH", "GOLD_LABELS_REVIEW_PATH"]
    out = {name: tmp_path / f"{name}.csv" for name in names}
    for name, path in out.items():
        monkeypatch.setattr(config, name, path)
    ids = ["a", "b", "c"]
    pd.DataFrame({"review_id": ids, "phase": "evaluacion", "text": ids,
                  "translation_es": ids}).to_csv(out["GOLD_SAMPLE_PATH"], index=False)
    save_label("a", "negativo", ["demora"], path=out["GOLD_LABELS_PATH"])
    return out


def open_tool():
    app = testing.AppTest.from_file(str(ROOT / "tools" / "labeling.py"), default_timeout=60).run()
    assert not app.exception
    return app


def answer(app, sentiment):
    app.radio[0].set_value(sentiment)
    next(b for b in app.button if b.label == "Guardar y seguir").click()
    app.run()
    assert not app.exception


def test_review_starts_blank_and_keeps_the_original_labels(paths):
    save_label("a", "negativo", ["demora"], path=paths["GOLD_LABELS_FIRST_PASS_PATH"])
    app = open_tool()
    assert "repaso" in app.caption[0].value
    assert app.radio[0].value is None and "negativo" not in app.caption[0].value

    answer(app, "positivo")
    assert load_labels(paths["GOLD_LABELS_REVIEW_PATH"])["sentiment"].tolist() == ["positivo"]
    assert load_labels(paths["GOLD_LABELS_PATH"])["sentiment"].tolist() == ["negativo"]

    answer(app, "neutro")  # la siguiente es nueva
    assert load_labels(paths["GOLD_LABELS_PATH"])["review_id"].tolist() == ["a", "b"]
    assert load_labels(paths["GOLD_LABELS_REVIEW_PATH"])["review_id"].tolist() == ["a"]


def test_sample_without_translations_shows_only_the_original(paths):
    sample = pd.read_csv(paths["GOLD_SAMPLE_PATH"]).drop(columns="translation_es")
    sample.to_csv(paths["GOLD_SAMPLE_PATH"], index=False)
    assert "**Traducción**" not in [m.value for m in open_tool().markdown]


def test_without_review_it_continues_with_the_pending_ones(paths):
    app = open_tool()
    assert app.caption[0].value.startswith("Reseña 2")
    answer(app, "positivo")
    assert load_labels(paths["GOLD_LABELS_PATH"])["review_id"].tolist() == ["a", "b"]
