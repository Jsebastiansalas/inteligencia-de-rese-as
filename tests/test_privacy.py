import pytest

from src.data.privacy import PersonalDataFilter, mask_personal_data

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


@pytest.mark.parametrize("number", [
    "(11) 98765-4321", "123.456.789-09", "55.11.98765.4321", "11-98-7654321", "11.98.7654.3210",
])
def test_long_numbers_are_masked(number):
    assert mask_personal_data(f"contato {number} obrigado") == "contato [número] obrigado"


@pytest.mark.parametrize("text", ["cel11987654321", "cpf12345678909", "zap 11987654321obrigado"])
def test_long_numbers_attached_to_letters_are_masked(text):
    assert "[número]" in mask_personal_data(text) and "1" not in mask_personal_data(text)


@pytest.mark.parametrize("dates", ["15/08/2018", "15/08/2018 - 20/08/2018", "24-01-2017", "dia 5.8.18 até 20.8.18"])
def test_dates_are_kept(dates):
    assert mask_personal_data(dates) == dates
