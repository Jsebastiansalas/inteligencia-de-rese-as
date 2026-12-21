import pandas as pd
import pytest

from src.data.privacy import mask_personal_data
from src.evaluate.labels import build_sample, load_labels, save_label


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("meu fone 11 91234 5678 obrigado", "meu fone [número] obrigado"),
        ("ligue (11) 91234-5678.", "ligue [número]."),
        ("cpf 123.456.789-00", "cpf [número]"),
        ("pedido 0212345678", "pedido [número]"),
        ("escreva para ana.teste@example.com.br já", "escreva para [correo] já"),
        ("chegou dia 22/08/2017", "chegou dia 22/08/2017"),
        ("de 15/08/2018 a 20/08/2018", "de 15/08/2018 a 20/08/2018"),
        ("cartucho 933XL, paguei 1.250,00", "cartucho 933XL, paguei 1.250,00"),
        ("medidas 50x70x16", "medidas 50x70x16"),
    ],
)
def test_mask_personal_data(text, expected):
    assert mask_personal_data(text) == expected


def test_build_sample_is_reproducible_and_weighted():
    test = pd.DataFrame(
        {
            "review_id": [f"r{i}" for i in range(100)],
            "text": ["fone 11 91234-5678"] * 100,
            "sentiment": ["negativo"] * 20 + ["positivo"] * 80,
        }
    )
    sizes = {"negativo": 10, "positivo": 10}
    sample = build_sample(test, sizes)
    assert sample.equals(build_sample(test, sizes))
    assert sample["review_id"].is_unique
    assert sample.groupby("stratum")["weight"].first().to_dict() == {"negativo": 2, "positivo": 8}
    assert set(sample["text"]) == {"fone [número]"}


def test_save_label_adds_and_replaces(tmp_path):
    path = tmp_path / "labels.csv"
    assert load_labels(path).empty
    save_label("r1", "negativo", ["demora", "defectuoso"], path=path)
    save_label("r2", "positivo", [], path=path)
    save_label("r1", "neutro", ["demora"], unsure=True, path=path)
    labels = load_labels(path).set_index("review_id")
    assert len(labels) == 2
    assert labels.loc["r1"].to_dict() == {"sentiment": "neutro", "topics": "demora", "unsure": True}
    assert labels.loc["r2", "topics"] == ""
