import pandas as pd
import pytest

testing = pytest.importorskip("streamlit.testing.v1")

from src.classify.taxonomy import TAXONOMY
from src.config import ROOT
from src.evaluate import quality as quality_module
from src.evaluate.compare import rater_consistency, topic_f1_interval
from src.evaluate.labels import apply_review
from src.evaluate.quality import BASELINE, LLM, manual_evaluation, star_agreement

IDS = [f"r{i}" for i in range(9)]
SENTIMENT = ["negativo", "neutro", "positivo"] * 3


@pytest.fixture
def evaluation():
    gold = pd.DataFrame({"review_id": IDS, "sentiment": SENTIMENT, "weight": 1.0,
                         "topics": [["demora"], ["demora"], []] * 3})
    baseline = pd.DataFrame({"review_id": IDS, "predicted": "negativo"})
    llm = pd.DataFrame({"review_id": IDS, "sentiment": SENTIMENT, "topics": [["demora"], [], []] * 3})
    return manual_evaluation(gold, baseline, llm)


def test_star_agreement_is_measured_per_group():
    sample = pd.DataFrame({"review_id": ["a", "b", "c"], "stratum": ["negativo", "negativo", "neutro"]})
    predicted = pd.Series({"a": "negativo", "b": "neutro", "c": "neutro"})
    out = star_agreement(sample, {LLM: predicted}).set_index("medida")
    assert out["valor"].to_dict() == {"negativo": 0.5, "neutro": 1.0}
    assert out["n"].to_dict() == {"negativo": 2, "neutro": 1}


def test_manual_evaluation_scores_models_and_topics(evaluation):
    sentiment = evaluation[evaluation["seccion"] == "manual"].set_index("modelo")["valor"]
    assert sentiment[LLM] == 1 and sentiment[BASELINE] < 0.5
    delay = evaluation[evaluation["medida"] == "demora"].set_index("seccion")["valor"]
    assert delay["problema:precision"] == 1 and delay["problema:recall"] == 0.5


def test_weighted_accuracy_restores_the_real_proportions():
    gold = pd.DataFrame({"review_id": ["a", "b"], "sentiment": ["negativo", "positivo"],
                         "weight": [1.0, 9.0], "topics": [[], []]})
    baseline = pd.DataFrame({"review_id": ["a", "b"], "predicted": "negativo"})
    llm = pd.DataFrame({"review_id": ["a", "b"], "sentiment": "positivo", "topics": [[], []]})
    out = manual_evaluation(gold, baseline, llm)
    weighted = out[out["seccion"] == "manual_ponderado"].set_index("modelo")["valor"]
    assert weighted[LLM] == pytest.approx(0.9) and weighted[BASELINE] == pytest.approx(0.1)


def test_topic_interval_contains_the_score(evaluation):
    f1 = evaluation[evaluation["seccion"] == "problema:f1"].set_index("medida")
    overall = f1.loc["global (micro)"]
    assert overall["bajo"] <= overall["valor"] <= overall["alto"]
    assert overall["bajo"] < overall["alto"]
    assert pd.isna(f1.loc["demora", "bajo"])


def test_topic_interval_is_exact_when_the_model_never_fails():
    topics = [["demora"], ["calidad", "atencion"], ["otro"]]
    assert topic_f1_interval(topics, topics) == (1, 1)


def labels_of(**answers):
    rows = [(key, sentiment, topics, False) for key, (sentiment, topics) in answers.items()]
    return pd.DataFrame(rows, columns=["review_id", "sentiment", "topics", "unsure"])


def test_the_review_replaces_only_the_reviewed_labels():
    first = labels_of(a=("negativo", "demora"), b=("positivo", ""))
    out = apply_review(first, labels_of(a=("neutro", "otro"))).set_index("review_id")
    assert out["sentiment"].to_dict() == {"a": "neutro", "b": "positivo"}
    assert out.loc["a", "topics"] == "otro"


def test_rater_consistency_ignores_topic_order():
    first = labels_of(a=("negativo", "demora;otro"), b=("positivo", ""), c=("negativo", "demora"))
    second = labels_of(c=("neutro", "calidad"), b=("positivo", ""), a=("negativo", "otro;demora"))
    out = rater_consistency(first, second)
    assert out["sentimiento_iguales"] == out["problemas_iguales"] == pytest.approx(2 / 3)
    assert out["problemas_f1"] == pytest.approx(2 / 3)


@pytest.mark.parametrize("labels, published", [(quality_module.MIN_LABELS - 1, False),
                                               (quality_module.MIN_LABELS, True)])
def test_results_are_published_only_with_enough_labels(tmp_path, monkeypatch, labels, published):
    ids = [f"r{i}" for i in range(labels)]
    pd.DataFrame({"review_id": ids, "stratum": "negativo"}).to_csv(tmp_path / "sample.csv", index=False)
    pd.DataFrame({"review_id": ids, "predicted": "negativo"}).to_parquet(tmp_path / "base.parquet")
    llm = pd.DataFrame({"review_id": ids, "sentiment": "negativo", "topics": [["demora"]] * labels})
    usage = pd.DataFrame({"reviews": [1], "input_tokens": [1], "output_tokens": [1], "seconds": [1]})
    monkeypatch.setattr(quality_module, "GOLD_SAMPLE_PATH", tmp_path / "sample.csv")
    monkeypatch.setattr(quality_module, "BASELINE_PREDICTIONS_PATH", tmp_path / "base.parquet")
    monkeypatch.setattr(
        quality_module, "read_jsonl", lambda path: usage if path.stem.endswith("_usage") else llm)
    monkeypatch.setattr(quality_module, "load_gold", lambda: llm.assign(weight=1.0))
    monkeypatch.setattr(quality_module, "GOLD_LABELS_FIRST_PASS_PATH", tmp_path / "first.csv")
    monkeypatch.setattr(quality_module, "GOLD_LABELS_REVIEW_PATH", tmp_path / "review.csv")
    out = quality_module.build_quality()
    assert ("manual" in set(out["seccion"])) is published


def test_page_shows_the_final_evaluation(evaluation, monkeypatch):
    from app import common

    real = pd.read_parquet(ROOT / "app" / "data" / "quality.parquet")
    pending = real[real["seccion"].isin(["avance", "costo", "estrellas"])]
    monkeypatch.setattr(common, "load", lambda name: pd.concat([pending, evaluation]))
    script = ROOT / "app" / "views" / "quality.py"
    app = testing.AppTest.from_file(str(script), default_timeout=60).run()
    assert not app.exception and not app.warning
    assert "100 %" in [m.value.replace("\u00a0", " ") for m in app.metric]
    assert len(app.dataframe[0].value) == len(TAXONOMY)
