"""Métricas de clasificación, comunes a la línea base y al LLM."""

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score, precision_recall_fscore_support

SENTIMENTS = ["negativo", "neutro", "positivo"]


def class_report(y_true, y_pred, labels=SENTIMENTS) -> pd.DataFrame:
    """Precisión, recall y F1 por clase, más el promedio macro (todas pesan igual)."""
    p, r, f, n = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average=None, zero_division=0
    )
    out = pd.DataFrame({"precision": p, "recall": r, "f1": f, "reseñas": n}, index=labels)
    out.loc["macro"] = [p.mean(), r.mean(), f.mean(), n.sum()]
    out["reseñas"] = out["reseñas"].astype(int)
    return out


def confusion_table(y_true, y_pred, labels=SENTIMENTS) -> pd.DataFrame:
    """Matriz de confusión: filas = etiqueta real, columnas = predicción."""
    return pd.DataFrame(
        confusion_matrix(y_true, y_pred, labels=labels),
        index=pd.Index(labels, name="real"),
        columns=pd.Index(labels, name="predicho"),
    )


def macro_f1_interval(y_true, y_pred, n_boot=300, seed=42, labels=SENTIMENTS):
    """Intervalo del 95 % del F1 macro, remuestreando el conjunto de prueba."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    rng = np.random.default_rng(seed)
    scores = []
    for _ in range(n_boot):
        i = rng.integers(0, len(y_true), len(y_true))
        scores.append(
            f1_score(y_true[i], y_pred[i], labels=labels, average="macro", zero_division=0)
        )
    low, high = np.quantile(scores, [0.025, 0.975])
    return float(low), float(high)
