"""Muestra de reseñas para etiquetar a mano y lectura/escritura de las etiquetas.

Uso (crea la muestra una sola vez):
    python -m src.evaluate.labels
"""

from pathlib import Path

import pandas as pd

from src.classify.baseline import load_split
from src.config import GOLD_LABELS_PATH, GOLD_LABELS_REVIEW_PATH, GOLD_SAMPLE_PATH, SEED
from src.data.privacy import mask_personal_data

# Más quejas que en la realidad, para tener ejemplos suficientes de cada problema.
# La columna `weight` permite volver a las proporciones reales.
SAMPLE_SIZES = {"negativo": 150, "neutro": 75, "positivo": 75}
# Las primeras sirvieron para aclarar la guía y practicar con ella: no cuentan en la evaluación
# final. El corte se fijó sin haber comparado las reseñas 52 a 80 con ningún modelo.
CALIBRATION_SIZE = 80
EVALUATION_GOAL = 100  # etiquetas de evaluación con las que se mide la precisión
LABEL_COLUMNS = ["review_id", "sentiment", "topics", "unsure"]


def build_sample(test: pd.DataFrame, sizes: dict[str, int] = SAMPLE_SIZES) -> pd.DataFrame:
    """Muestra al azar por grupo de estrellas, tomada del conjunto de prueba.

    Así la línea base tampoco ha visto estas reseñas y la comparación es justa.
    """
    parts = []
    for stratum, n in sizes.items():
        group = test[test["sentiment"] == stratum]
        picked = group.sample(n, random_state=SEED)
        parts.append(picked.assign(stratum=stratum, weight=len(group) / n))
    out = pd.concat(parts).sample(frac=1, random_state=SEED)  # mezcla los grupos
    out["text"] = out["text"].map(mask_personal_data)
    out = out.reset_index(drop=True)
    out["phase"] = ["calibracion" if i < CALIBRATION_SIZE else "evaluacion" for i in out.index]
    return out[["review_id", "phase", "stratum", "weight", "text"]]


def load_labels(path: Path = GOLD_LABELS_PATH) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=LABEL_COLUMNS)
    return pd.read_csv(path, dtype={"topics": str}, keep_default_na=False)


def apply_review(labels: pd.DataFrame, review: pd.DataFrame) -> pd.DataFrame:
    """Etiquetas finales: en las reseñas repasadas vale la segunda respuesta."""
    kept = labels[~labels["review_id"].isin(review["review_id"])]
    return pd.concat([kept, review], ignore_index=True)


def final_labels() -> pd.DataFrame:
    return apply_review(load_labels(), load_labels(GOLD_LABELS_REVIEW_PATH))


def save_label(
    review_id: str,
    sentiment: str,
    topics: list[str],
    unsure: bool = False,
    path: Path = GOLD_LABELS_PATH,
) -> pd.DataFrame:
    """Guarda o reemplaza la etiqueta de una reseña. Los temas van separados por `;`."""
    labels = load_labels(path)
    row = pd.DataFrame([[review_id, sentiment, ";".join(topics), unsure]], columns=LABEL_COLUMNS)
    kept = labels[labels["review_id"] != review_id]
    labels = row if kept.empty else pd.concat([kept, row], ignore_index=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Escribe aparte y luego reemplaza: un corte a mitad no daña lo ya etiquetado.
    tmp = path.with_suffix(".tmp")
    labels.to_csv(tmp, index=False)
    tmp.replace(path)
    return labels


def main() -> None:
    if GOLD_SAMPLE_PATH.exists():
        raise SystemExit(f"Ya existe {GOLD_SAMPLE_PATH}. No se reemplaza para no perder el trabajo.")
    _, test = load_split()
    sample = build_sample(test)
    GOLD_SAMPLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    sample.to_csv(GOLD_SAMPLE_PATH, index=False)
    print(f"{len(sample)} reseñas guardadas en {GOLD_SAMPLE_PATH}")


if __name__ == "__main__":
    main()
