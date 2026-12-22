import pytest

from src.data.privacy import PersonalDataFilter

CORPUS = ["Produto chegou. Não recebi o produto, a loja não responde", "produto não chegou"] * 10


@pytest.mark.parametrize("text", [
    "meu nome é ana e o produto não chegou",
    "O produto não chegou. Att. Milton",
    "a loja não responde, Renata",
    "produto não chegou, contato: ana@correo.com",
    "produto não chegou, 11 98765-4321",
    "produto não chegou, veja https://prntscr.com/abc",
])
def test_texts_that_may_identify_someone_are_flagged(text):
    assert PersonalDataFilter(CORPUS).is_suspicious(text)


@pytest.mark.parametrize("text", ["Produto não chegou", "NÃO RECEBI O PRODUTO", "a Loja não responde"])
def test_ordinary_texts_are_kept(text):
    assert not PersonalDataFilter(CORPUS).is_suspicious(text)
