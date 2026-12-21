import numpy as np
import pandas as pd
import pytest

from src.classify import taxonomy
from src.classify.taxonomy import MIXED, NO_COMPLAINT, TAXONOMY, UNCLUSTERED, attach_categories
from src.config import TOPIC_MAPPING_PATH
from src.features.embeddings import cache_key, get_embeddings


def test_embeddings_are_computed_once(tmp_path):
    calls = []

    def fake_encoder(texts, model_name):
        calls.append(texts)
        return np.array([[len(t)] for t in texts])

    first = get_embeddings(["a", "bbb"], "m", tmp_path, fake_encoder)
    second = get_embeddings(["a", "bbb"], "m", tmp_path, fake_encoder)
    assert first.tolist() == second.tolist() == [[1], [3]]
    assert len(calls) == 1


def test_cache_key_depends_on_order_and_model():
    keys = {cache_key(["a", "b"], "m"), cache_key(["b", "a"], "m"), cache_key(["a", "b"], "m2")}
    assert len(keys) == 3


def test_mapping_file_uses_known_categories():
    mapping = pd.read_csv(TOPIC_MAPPING_PATH)
    assert mapping["topic"].is_unique
    assert set(mapping["categoria"]) <= {*TAXONOMY, MIXED, NO_COMPLAINT}


@pytest.fixture
def mapping_file(tmp_path, monkeypatch):
    path = tmp_path / "mapping.csv"
    pd.DataFrame(
        {"topic": [0, 1], "palabras": ["nao recebi", "bom"], "categoria": ["no_recibido", "sin_queja"]}
    ).to_csv(path, index=False)
    monkeypatch.setattr(taxonomy, "TOPIC_MAPPING_PATH", path)


def test_attach_categories(mapping_file):
    topics = pd.DataFrame({"topic": [1, 0, -1]})
    summary = pd.DataFrame({"palabras": ["x", "nao recebi", "bom"]}, index=[-1, 0, 1])
    assert attach_categories(topics, summary).tolist() == ["sin_queja", "no_recibido", UNCLUSTERED]


def test_attach_categories_rejects_changed_topics(mapping_file):
    summary = pd.DataFrame({"palabras": ["bom", "nao recebi"]}, index=[0, 1])
    with pytest.raises(ValueError, match="cambiaron"):
        attach_categories(pd.DataFrame({"topic": [0]}), summary)
