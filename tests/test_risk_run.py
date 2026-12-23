import pandas as pd
import pytest

from src.risk import run


@pytest.mark.parametrize("month", ["2018-03-01", "2018-08-01"])
def test_develop_never_reads_reserved_months(month):
    with pytest.raises(ValueError, match="reservado"):
        run.develop([pd.Timestamp("2018-02-01"), pd.Timestamp(month)])


def test_reserve_refuses_a_different_choice(tmp_path, monkeypatch):
    saved = tmp_path / "reserve.json"
    saved.write_text('{"huella": "otra"}', encoding="utf-8")
    monkeypatch.setattr(run, "load_orders", lambda: pytest.fail("no debe leer los datos"))
    with pytest.raises(RuntimeError, match="ya se abrieron"):
        run.reserve(tmp_path)
    assert saved.read_text(encoding="utf-8") == '{"huella": "otra"}'


def test_fingerprint_changes_with_the_method(monkeypatch):
    before = run.fingerprint()
    assert before == run.fingerprint()
    monkeypatch.setattr(run, "METHOD", "regla_ruta")
    assert run.fingerprint() != before
