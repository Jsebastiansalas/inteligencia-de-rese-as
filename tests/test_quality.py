import pandas as pd
import pytest

testing = pytest.importorskip("streamlit.testing.v1")

from src.classify.taxonomy import TAXONOMY
from src.config import ROOT
from src.evaluate import quality as quality_module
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
    assert "1,00" in [m.value for m in app.metric]
    assert len(app.dataframe[0].value) == len(TAXONOMY)
