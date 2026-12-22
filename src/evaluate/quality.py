"""Resumen de la calidad de los modelos para el dashboard.

Con etiquetas manuales suficientes incluye la evaluación final. Mientras tanto, solo compara el
sentimiento con las estrellas, que son una referencia imperfecta.
"""

import pandas as pd

from src.classify.llm import MODELS
from src.classify.llm_classifier import cost_summary, read_jsonl, results_path, usage_path
from src.config import BASELINE_PREDICTIONS_PATH, GOLD_SAMPLE_PATH
from src.evaluate.compare import compare, load_gold, topic_report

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
    """F1 de sentimiento de los dos modelos y resultado del LLM en cada problema."""
    table = compare(gold, baseline, {LLM: llm}).rename(index={"línea base": BASELINE})
    rows = [
        ["manual", model, "sentimiento", r["sentimiento_f1"], r["ic95_bajo"], r["ic95_alto"], r["reseñas"]]
        for model, r in table.iterrows()
    ]
    both = gold.merge(llm, on="review_id", suffixes=("", "_llm"))
    report = topic_report(both["topics"].tolist(), both["topics_llm"].tolist())
    for topic, r in report.iterrows():
        for measure in ("precision", "recall", "f1"):
            rows.append([f"problema:{measure}", LLM, topic, r[measure], None, None, r["reseñas"]])
    return pd.DataFrame(rows, columns=COLUMNS)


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
    numbers = dict.fromkeys(["valor", "bajo", "alto", "n"], float)
    return pd.concat([part.astype(numbers) for part in parts], ignore_index=True)
