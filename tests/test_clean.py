import pandas as pd
import pytest

from src.data.clean import clean_reviews, combine_text, delay_group, sentiment_from_score


def make_df(rows):
    base = {
        "review_id": "r1",
        "order_id": "o1",
        "review_score": 5,
        "review_comment_title": None,
        "review_comment_message": None,
        "review_creation_date": "2018-01-16",
        "order_delivered_customer_date": "2018-01-15 10:00",
        "delay_days": 0,
    }
    df = pd.DataFrame([base | r for r in rows])
    for col in ("review_creation_date", "order_delivered_customer_date"):
        df[col] = pd.to_datetime(df[col], format="mixed")
    df["delay_days"] = df["delay_days"].astype("float")
    return df


@pytest.mark.parametrize(
    ("title", "message", "expected"),
    [
        (None, "Chegou atrasado,\r\nmuito  ruim ", "Chegou atrasado, muito ruim"),
        ("Recomendo", "Ótimo produto", "Recomendo | Ótimo produto"),
        ("Recomendo", None, "Recomendo"),
        (None, None, ""),
        ("10", "👍", ""),
    ],
)
def test_combine_text(title, message, expected):
    assert combine_text(title, message) == expected


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        (-3, "A tiempo"),
        (0, "A tiempo"),
        (1, "1-7 días tarde"),
        (7, "1-7 días tarde"),
        (8, "Más de 7 días tarde"),
        (None, "Sin entrega registrada"),
        (float("nan"), "Sin entrega registrada"),
    ],
)
def test_delay_group_limits(days, expected):
    assert delay_group(days) == expected


def test_sentiment_from_score():
    assert [sentiment_from_score(s) for s in range(1, 6)] == [
        "negativo", "negativo", "neutro", "positivo", "positivo",
    ]


def test_repeated_review_keeps_worst_delivery():
    out = clean_reviews(
        make_df([
            {"order_id": "o1", "delay_days": -2},
            {"order_id": "o2", "delay_days": 9},
            {"review_id": "r2", "order_id": "o3", "delay_days": 20},
            {"review_id": "r2", "order_id": "o4", "delay_days": None},
        ])
    ).set_index("review_id")
    assert len(out) == 2
    assert out.loc["r1", "order_id"] == "o2"
    assert out.loc["r1", "n_orders"] == 2
    assert out.loc["r2", "order_id"] == "o4"
    assert out.loc["r2", "delay_group"] == "Sin entrega registrada"


def test_reviewed_before_delivery():
    out = clean_reviews(
        make_df([
            {"review_id": "antes", "review_creation_date": "2018-01-14"},
            {"review_id": "mismo_dia", "review_creation_date": "2018-01-15"},
            {"review_id": "sin_entrega", "order_delivered_customer_date": None},
        ])
    ).set_index("review_id")
    assert out["reviewed_before_delivery"].to_dict() == {
        "antes": True, "mismo_dia": False, "sin_entrega": False,
    }
