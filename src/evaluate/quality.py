"""Resumen de la calidad de los modelos para el dashboard.

Con etiquetas manuales suficientes incluye la evaluación final. Mientras tanto, solo compara el
sentimiento con las estrellas, que son una referencia imperfecta.
"""

import pandas as pd

from src.classify.llm import MODELS
from src.classify.llm_classifier import cost_summary, read_jsonl, results_path, usage_path
from src.config import (
    BASELINE_PREDICTIONS_PATH,
    GOLD_LABELS_FIRST_PASS_PATH,
    GOLD_LABELS_REVIEW_PATH,
    GOLD_SAMPLE_PATH,
)
from src.evaluate.compare import (
    compare,
    load_gold,
    rater_consistency,
    topic_f1_interval,
    topic_report,
)
from src.evaluate.labels import load_labels

MODEL = "flash-lite"  # el que clasificó las quejas
BASELINE, LLM = "Línea base", "Gemini"
MIN_LABELS = 50  # con menos, el margen de error es demasiado grande para publicarlo
COLUMNS = ["seccion", "modelo", "medida", "valor", "bajo", "alto", "n"]


def star_agreement(sample: pd.DataFrame, predictions: dict[str, pd.Series]) -> pd.DataFrame:
    """Parte de cada grupo de estrellas en la que el modelo da el sentimiento esperado."""
    rows = []
    for model, predicted in predictions.items():
        hits = sample["review_id"].map(predicted) == sample["stratum"]
        for stratum, group in hits.groupby(sample["stratum"]):
            rows.append(["estrellas", model, stratum, group.mean(), None, None, len(group)])
    return pd.DataFrame(rows, columns=COLUMNS)


def manual_evaluation(gold: pd.DataFrame, baseline: pd.DataFrame, llm: pd.DataFrame) -> pd.DataFrame:
    """Aciertos de sentimiento de los dos modelos y resultado del LLM en cada problema."""
    table = compare(gold, baseline, {LLM: llm}).rename(index={"línea base": BASELINE})
    rows = [
        ["manual", model, "sentimiento", r["aciertos"], r["aciertos_bajo"], r["aciertos_alto"], r["reseñas"]]
        for model, r in table.iterrows()
    ] + [
        ["manual_ponderado", model, "sentimiento", r["aciertos_ponderado"], None, None, r["reseñas"]]
        for model, r in table.iterrows()
    ]
    both = gold.merge(llm, on="review_id", suffixes=("", "_llm"))
    true, predicted = both["topics"].tolist(), both["topics_llm"].tolist()
    report = topic_report(true, predicted)
    low, high = topic_f1_interval(true, predicted)
    for topic, r in report.iterrows():
        for measure in ("precision", "recall", "f1"):
            limits = (low, high) if (topic, measure) == ("global (micro)", "f1") else (None, None)
            rows.append([f"problema:{measure}", LLM, topic, r[measure], *limits, r["reseñas"]])
    return pd.DataFrame(rows, columns=COLUMNS)


def person_consistency(first: pd.DataFrame, second: pd.DataFrame) -> pd.DataFrame:
    """Acuerdo de la persona consigo misma, para comparar con el del modelo."""
    r = rater_consistency(first, second)
    n = r["reseñas"]
    return pd.DataFrame([
        ["consistencia", "Persona", "sentimiento", r["sentimiento_iguales"], None, None, n],
        ["consistencia", "Persona", "problemas_f1", r["problemas_f1"], r["ic95_bajo"], r["ic95_alto"], n],
    ], columns=COLUMNS)


def build_quality() -> pd.DataFrame:
    sample = pd.read_csv(GOLD_SAMPLE_PATH)
    baseline = pd.read_parquet(BASELINE_PREDICTIONS_PATH)
    llm = read_jsonl(results_path(MODEL))
    sample = sample[sample["review_id"].isin(llm["review_id"])]
    gold = load_gold()
    usd = cost_summary(read_jsonl(usage_path(results_path(MODEL))), MODELS[MODEL])["usd_por_1000"]
    parts = [
        pd.DataFrame([
            ["avance", "", "etiquetas", len(gold), None, None, len(gold)],
            ["costo", LLM, "usd_por_1000", usd, None, None, len(llm)],
        ], columns=COLUMNS),
        star_agreement(sample, {
            BASELINE: baseline.set_index("review_id")["predicted"],
            LLM: llm.set_index("review_id")["sentiment"],
        }),
    ]
    if len(gold) >= MIN_LABELS:
        parts.append(manual_evaluation(gold, baseline, llm))
        first, second = load_labels(GOLD_LABELS_FIRST_PASS_PATH), load_labels(GOLD_LABELS_REVIEW_PATH)
        if len(second) >= MIN_LABELS:
            parts.append(person_consistency(first, second))
    numbers = dict.fromkeys(["valor", "bajo", "alto", "n"], float)
    return pd.concat([part.astype(numbers) for part in parts], ignore_index=True)
