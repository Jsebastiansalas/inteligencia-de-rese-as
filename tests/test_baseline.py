import pandas as pd
import pytest

from src.classify import baseline
from src.evaluate.metrics import class_report, confusion_table, macro_f1_interval


def test_class_report_known_values():
    y_true = ["negativo", "negativo", "neutro", "positivo"]
    y_pred = ["negativo", "positivo", "positivo", "positivo"]
    report = class_report(y_true, y_pred)
    assert report.loc["negativo", "precision"] == 1
    assert report.loc["negativo", "recall"] == 0.5
    assert report.loc["neutro", "f1"] == 0
    assert report.loc["positivo", "f1"] == pytest.approx(0.5)
    assert report.loc["macro", "f1"] == pytest.approx((2 / 3 + 0 + 0.5) / 3)


def test_confusion_table_rows_are_real_labels():
    table = confusion_table(["negativo"], ["positivo"])
    assert table.loc["negativo", "positivo"] == 1
    assert table.to_numpy().sum() == 1


def test_macro_f1_interval_perfect_prediction():
    y = ["negativo", "neutro", "positivo"] * 50
    assert macro_f1_interval(y, y, n_boot=20) == (1.0, 1.0)


def test_word_features_keep_negation():
    analyze = baseline.word_tfidf().build_analyzer()
    assert "nao recomendo" in analyze("Não recomendo")


def test_split_is_reproducible_and_disjoint(tmp_path, monkeypatch):
    path = tmp_path / "reviews.parquet"
    pd.DataFrame(
        {
            "review_id": [f"r{i:03}" for i in range(100)],
            "text": [f"texto {i}" if i < 90 else "" for i in range(100)],
            "has_text": [i < 90 for i in range(100)],
            "sentiment": ["negativo", "neutro", "positivo"] * 33 + ["negativo"],
        }
    ).to_parquet(path)
    monkeypatch.setattr(baseline, "REVIEWS_CLEAN_PATH", path)
    train, test = baseline.load_split()
    _, test_again = baseline.load_split()
    assert len(train) + len(test) == 90
    assert not set(train["review_id"]) & set(test["review_id"])
    assert list(test["review_id"]) == list(test_again["review_id"])


def test_seen_in_training_ignores_case():
    train = pd.DataFrame({"text": ["Muito bom"]})
    test = pd.DataFrame({"text": ["muito BOM", "ruim"]})
    assert baseline.seen_in_training(train, test).tolist() == [True, False]


def test_choose_model_prefers_simplest_on_tie():
    scores = pd.Series({"mínimo": 0.26, "simple": 0.666, "complejo": 0.668})
    assert baseline.choose_model(scores) == "simple"
    assert baseline.choose_model(scores, tolerance=0.001) == "complejo"
