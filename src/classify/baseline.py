"""Línea base de sentimiento: TF-IDF + regresión logística.

La etiqueta sale de las estrellas (1-2 negativo, 3 neutro, 4-5 positivo).

Uso:
    python -m src.classify.baseline
"""

import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline, make_union

from src.config import BASELINE_CV_PATH, BASELINE_PREDICTIONS_PATH, REVIEWS_CLEAN_PATH, SEED
from src.evaluate.metrics import class_report, macro_f1_interval


def word_tfidf() -> TfidfVectorizer:
    # Sin quitar stopwords: "não" cambia el sentido de la frase.
    return TfidfVectorizer(ngram_range=(1, 2), min_df=3, sublinear_tf=True, strip_accents="unicode")


def char_tfidf() -> TfidfVectorizer:
    # Trozos de palabra: toleran las faltas de ortografía.
    return TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), min_df=5, sublinear_tf=True, strip_accents="unicode"
    )


def logreg(balanced: bool = True) -> LogisticRegression:
    return LogisticRegression(max_iter=1000, class_weight="balanced" if balanced else None)


def candidates() -> dict:
    """Variantes a comparar, de la más simple a la más compleja."""
    return {
        "Siempre la clase mayoritaria": DummyClassifier(strategy="most_frequent"),
        "Palabras, sin balancear": make_pipeline(word_tfidf(), logreg(balanced=False)),
        "Palabras": make_pipeline(word_tfidf(), logreg()),
        "Palabras + trozos de palabra": make_pipeline(
            make_union(word_tfidf(), char_tfidf()), logreg()
        ),
    }


def load_split() -> tuple[pd.DataFrame, pd.DataFrame]:
    """80 % entrenamiento y 20 % prueba, con la misma proporción de clases."""
    df = pd.read_parquet(REVIEWS_CLEAN_PATH)
    df = df[df["has_text"]].sort_values("review_id")
    return train_test_split(df, test_size=0.2, stratify=df["sentiment"], random_state=SEED)


def compare_models(train: pd.DataFrame) -> pd.Series:
    """F1 macro medio de cada variante en validación cruzada, sin tocar la prueba."""
    cv = StratifiedKFold(3, shuffle=True, random_state=SEED)
    return pd.Series(
        {
            name: cross_val_score(
                model, train["text"], train["sentiment"], cv=cv, scoring="f1_macro", n_jobs=3
            ).mean()
            for name, model in candidates().items()
        },
        name="f1_macro_cv",
    )


def choose_model(scores: pd.Series, tolerance: float = 0.005) -> str:
    """La variante más simple entre las que prácticamente empatan con la mejor."""
    return scores[scores >= scores.max() - tolerance].index[0]


def seen_in_training(train: pd.DataFrame, test: pd.DataFrame) -> pd.Series:
    """Marca los textos de prueba idénticos a uno de entrenamiento (p. ej. "muito bom")."""
    return test["text"].str.lower().isin(set(train["text"].str.lower()))


def main() -> None:
    train, test = load_split()
    print(f"Entrenamiento: {len(train):,} · Prueba: {len(test):,}\n")

    scores = compare_models(train)
    print(scores.round(3).to_string())
    best = choose_model(scores)

    model = candidates()[best].fit(train["text"], train["sentiment"])
    pred = test[["review_id", "review_score", "text", "sentiment"]].copy()
    pred["predicted"] = model.predict(test["text"])
    pred["confidence"] = model.predict_proba(test["text"]).max(axis=1)
    pred["seen_in_training"] = seen_in_training(train, test)
    BASELINE_PREDICTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    scores.to_csv(BASELINE_CV_PATH, index_label="modelo")
    pred.to_parquet(BASELINE_PREDICTIONS_PATH, index=False)

    print(f"\nPrueba con '{best}'")
    print(class_report(pred["sentiment"], pred["predicted"]).round(3).to_string())
    low, high = macro_f1_interval(pred["sentiment"], pred["predicted"])
    print(f"F1 macro, intervalo del 95 %: {low:.3f} a {high:.3f}")

    new = pred[~pred["seen_in_training"]]
    print(f"\nSolo textos no vistos en entrenamiento ({len(new):,})")
    print(class_report(new["sentiment"], new["predicted"]).round(3).to_string())


if __name__ == "__main__":
    main()
