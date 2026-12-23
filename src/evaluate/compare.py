"""Compara la línea base y los LLM con las etiquetas hechas a mano.

Uso:
    python -m src.evaluate.compare                      # evaluación final
    python -m src.evaluate.compare --phase calibracion  # reseñas de práctica
"""

import argparse

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_recall_fscore_support
from sklearn.preprocessing import MultiLabelBinarizer

from src.classify.llm import MODELS
from src.classify.llm_classifier import cost_summary, read_jsonl, results_path, usage_path
from src.classify.taxonomy import TAXONOMY
from src.config import BASELINE_PREDICTIONS_PATH, GOLD_SAMPLE_PATH
from src.evaluate.labels import final_labels
from src.evaluate.metrics import SENTIMENTS, macro_f1_interval


def split_topics(topics: pd.Series) -> pd.Series:
    return topics.map(lambda t: [x for x in str(t).split(";") if x])


def rater_consistency(first: pd.DataFrame, second: pd.DataFrame) -> dict:
    """Cuánto coincide una persona consigo misma al etiquetar dos veces las mismas reseñas.

    Es la referencia para leer el resultado del modelo: con etiquetas que cambian de una ronda a
    otra, ningún modelo puede acercarse a 1.
    """
    both = first.merge(second, on="review_id", suffixes=("_1", "_2"))
    topics = [split_topics(both[c]).tolist() for c in ("topics_1", "topics_2")]
    low, high = topic_f1_interval(*topics)
    return {
        "reseñas": len(both),
        "sentimiento_iguales": (both["sentiment_1"] == both["sentiment_2"]).mean(),
        "problemas_iguales": sum(set(a) == set(b) for a, b in zip(*topics, strict=True)) / len(both),
        "problemas_f1": topic_report(*topics).loc["global (micro)", "f1"],
        "ic95_bajo": low,
        "ic95_alto": high,
    }


def load_gold(phase: str = "evaluacion") -> pd.DataFrame:
    """Reseñas de esa fase ya etiquetadas a mano, con su peso y los problemas como lista."""
    sample = pd.read_csv(GOLD_SAMPLE_PATH)
    population = sample.groupby("stratum")["weight"].sum()
    gold = sample[sample["phase"] == phase].merge(final_labels(), on="review_id")
    # El peso se reparte entre las que están etiquetadas de cada grupo
    gold["weight"] = gold["stratum"].map(population / gold["stratum"].value_counts())
    gold["topics"] = split_topics(gold["topics"])
    return gold


def topic_report(true: list[list[str]], predicted: list[list[str]]) -> pd.DataFrame:
    """Precisión, recall y F1 por problema. Una reseña puede tener varios."""
    encoder = MultiLabelBinarizer(classes=list(TAXONOMY)).fit([])
    y_true, y_pred = encoder.transform(true), encoder.transform(predicted)
    p, r, f, n = precision_recall_fscore_support(y_true, y_pred, average=None, zero_division=0)
    out = pd.DataFrame({"precision": p, "recall": r, "f1": f, "reseñas": n}, index=list(TAXONOMY))
    p, r, f, _ = precision_recall_fscore_support(y_true, y_pred, average="micro", zero_division=0)
    out.loc["global (micro)"] = [p, r, f, n.sum()]
    out["reseñas"] = out["reseñas"].astype(int)
    return out


def topic_f1_interval(
    true: list[list[str]], predicted: list[list[str]], n_boot: int = 1000, seed: int = 42
) -> tuple[float, float]:
    """Intervalo del 95 % del F1 global de problemas, remuestreando las reseñas."""
    encoder = MultiLabelBinarizer(classes=list(TAXONOMY)).fit([])
    y_true, y_pred = encoder.transform(true), encoder.transform(predicted)
    hits = (y_true * y_pred).sum(axis=1)
    marked = y_true.sum(axis=1) + y_pred.sum(axis=1)
    picks = np.random.default_rng(seed).integers(0, len(hits), (n_boot, len(hits)))
    scores = 2 * hits[picks].sum(axis=1) / np.maximum(marked[picks].sum(axis=1), 1)
    low, high = np.quantile(scores, [0.025, 0.975])
    return float(low), float(high)


def mean_interval(values, n_boot: int = 2000, seed: int = 42) -> tuple[float, float]:
    """Intervalo del 95 % de una media, remuestreando las reseñas."""
    values = np.asarray(values, dtype=float)
    picks = np.random.default_rng(seed).integers(0, len(values), (n_boot, len(values)))
    low, high = np.quantile(values[picks].mean(axis=1), [0.025, 0.975])
    return float(low), float(high)


def sentiment_scores(true: pd.Series, predicted: pd.Series, weight: pd.Series) -> dict:
    """Resultados en la muestra y, en los `ponderado`, con las proporciones reales de estrellas."""
    low, high = macro_f1_interval(true, predicted)
    hits = true.to_numpy() == predicted.to_numpy()
    hits_low, hits_high = mean_interval(hits)
    f1 = {"labels": SENTIMENTS, "average": "macro", "zero_division": 0}
    return {
        "reseñas": len(true),
        "aciertos": hits.mean(),
        "aciertos_bajo": hits_low,
        "aciertos_alto": hits_high,
        "aciertos_ponderado": np.average(hits, weights=weight),
        "sentimiento_f1": f1_score(true, predicted, **f1),
        "ic95_bajo": low,
        "ic95_alto": high,
        "sentimiento_f1_ponderado": f1_score(true, predicted, sample_weight=weight, **f1),
    }


def compare(gold: pd.DataFrame, baseline: pd.DataFrame, llm: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Una fila por modelo, todos sobre las mismas reseñas."""
    common = set(gold["review_id"]) & set(baseline["review_id"])
    for results in llm.values():
        common &= set(results["review_id"])
    gold = gold[gold["review_id"].isin(common)].set_index("review_id")
    if gold.empty:
        raise SystemExit("No hay reseñas etiquetadas que hayan clasificado todos los modelos.")

    predicted = baseline.set_index("review_id")["predicted"].loc[gold.index]
    rows = {"línea base": sentiment_scores(gold["sentiment"], predicted, gold["weight"])}
    for name, results in llm.items():
        results = results.set_index("review_id").loc[gold.index]
        rows[name] = sentiment_scores(gold["sentiment"], results["sentiment"], gold["weight"])
        report = topic_report(gold["topics"].tolist(), results["topics"].tolist())
        rows[name]["problemas_f1"] = report.loc["global (micro)", "f1"]
    return pd.DataFrame(rows).T


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara los modelos con las etiquetas a mano.")
    parser.add_argument("--phase", choices=["evaluacion", "calibracion"], default="evaluacion")
    phase = parser.parse_args().phase
    gold = load_gold(phase)
    if gold.empty:
        raise SystemExit(f"Todavía no hay etiquetas de {phase}. Etiqueta con tools/labeling.py.")
    llm = {name: read_jsonl(results_path(name)) for name in MODELS}
    llm = {name: results for name, results in llm.items() if len(results)}

    table = compare(gold, pd.read_parquet(BASELINE_PREDICTIONS_PATH), llm)
    for name in llm:
        costs = cost_summary(read_jsonl(usage_path(results_path(name))), MODELS[name])
        for key in ("usd_por_1000", "segundos_por_1000"):
            table.loc[name, key] = costs[key]
    print(f"{len(gold)} reseñas etiquetadas a mano ({phase})\n")
    print(table.astype(float).round(3).T.to_string())

    for name, results in llm.items():
        both = gold.merge(results, on="review_id", suffixes=("", "_llm"))
        print(f"\nProblemas · {name}")
        print(topic_report(both["topics"].tolist(), both["topics_llm"].tolist()).round(2).to_string())


if __name__ == "__main__":
    main()
