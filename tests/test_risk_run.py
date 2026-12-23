import pandas as pd
import pytest

from src.risk import run


@pytest.mark.parametrize("month", ["2018-03-01", "2018-08-01"])
def test_develop_never_reads_reserved_months(month):
    with pytest.raises(ValueError, match="reservado"):
        run.develop([pd.Timestamp("2018-02-01"), pd.Timestamp(month)])
