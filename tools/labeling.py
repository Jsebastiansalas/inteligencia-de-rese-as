"""Herramienta para etiquetar a mano las reseñas de prueba.

Las reseñas de `gold_labels_first_pass.csv` se vuelven a etiquetar desde cero, sin ver la respuesta
anterior ni la del modelo. Lo nuevo va a `gold_labels_review.csv` y no toca las etiquetas originales.

Uso:
    uv run --extra app streamlit run tools/labeling.py
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.classify.taxonomy import SENTIMENT_RULES, TAXONOMY, TOPIC_RULES
from src.config import (
    GOLD_LABELS_FIRST_PASS_PATH,
    GOLD_LABELS_PATH,
    GOLD_LABELS_REVIEW_PATH,
    GOLD_LABELS_ROUND1_PATH,
    GOLD_SAMPLE_PATH,
)
from src.evaluate.labels import EVALUATION_GOAL, load_labels, save_label
from src.evaluate.metrics import SENTIMENTS

st.set_page_config(page_title="Etiquetar reseñas", page_icon="🏷️")

sample = pd.read_csv(GOLD_SAMPLE_PATH)
in_review = sample["review_id"].isin(load_labels(GOLD_LABELS_FIRST_PASS_PATH)["review_id"])
review_ids = set(sample.loc[in_review, "review_id"])
labels = load_labels(GOLD_LABELS_PATH)
labels = pd.concat([
    labels[~labels["review_id"].isin(review_ids)], load_labels(GOLD_LABELS_REVIEW_PATH)
]).set_index("review_id")
round1 = load_labels(GOLD_LABELS_ROUND1_PATH).set_index("review_id")
done = sample["review_id"].isin(labels.index)


def next_pending(after: int = -1) -> int:
    """La siguiente sin etiquetar; si no quedan más adelante, la primera pendiente."""
    pending = done[~done].index
    later = pending[pending > after]
    if len(later):
        return int(later[0])
    return int(pending[0]) if len(pending) else min(after + 1, len(sample) - 1)


if "pos" not in st.session_state:
    st.session_state.pos = next_pending()

with st.sidebar:
    st.header("Cómo etiquetar")
    st.markdown("**Juzga solo lo que dice el texto.** Las estrellas están ocultas para no influirte.")
    st.markdown("**Sentimiento**")
    st.markdown("\n".join(f"- *{key}*: {rule}" for key, rule in SENTIMENT_RULES.items()))
    st.markdown("**Reglas para los problemas**")
    st.markdown("\n".join(f"- {rule}" for rule in TOPIC_RULES))
    st.markdown("**Problemas**")
    st.markdown("\n".join(f"- **{name}**: {text}" for name, text in TAXONOMY.values()))

evaluated = int((done & (sample["phase"] == "evaluacion")).sum())
reviewed = int((done & in_review).sum())
if reviewed < in_review.sum():
    st.progress(reviewed / in_review.sum(), text=f"Repaso: {reviewed} de {in_review.sum()}")
else:
    if len(review_ids):
        st.success("Repaso terminado. Las siguientes son reseñas nuevas.")
    st.progress(
        min(evaluated / EVALUATION_GOAL, 1.0),
        text=f"{evaluated} de {EVALUATION_GOAL} de la evaluación final",
    )
if evaluated >= EVALUATION_GOAL:
    st.success("¡Meta cumplida! Puedes revisar y corregir, o seguir etiquetando.")

pos = st.session_state.pos
row = sample.loc[pos]
previous, status = None, ""
if done[pos]:
    previous, status = labels.loc[row["review_id"]], " · ya etiquetada"
elif in_review[pos]:
    status = " · repaso, responde desde cero"
elif row["review_id"] in round1.index:
    previous, status = round1.loc[row["review_id"]], " · tu respuesta anterior, para revisar"

phase = "Práctica" if row["phase"] == "calibracion" else "Evaluación final"
st.caption(f"Reseña {pos + 1} · {phase}{status}")
with st.container(border=True):
    if pd.notna(translation := row.get("translation_es")):  # la muestra recién creada no la tiene
        st.markdown("**Traducción**")
        st.text(translation)
    st.markdown("**Original**")
    st.text(row["text"])

with st.form(f"form_{pos}", border=False, enter_to_submit=False):
    sentiment = st.radio(
        "Sentimiento",
        SENTIMENTS,
        index=SENTIMENTS.index(previous["sentiment"]) if previous is not None else None,
        horizontal=True,
    )
    selected = previous["topics"].split(";") if previous is not None else []
    topics = st.pills(
        "Problemas que menciona",
        list(TAXONOMY),
        selection_mode="multi",
        default=[t for t in selected if t],
        format_func=lambda key: TAXONOMY[key][0],
    )
    unsure = st.checkbox(
        "Tengo dudas con esta", value=bool(previous["unsure"]) if previous is not None else False
    )
    submitted = st.form_submit_button("Guardar y seguir", type="primary")

if submitted:
    if sentiment is None:
        st.warning("Elige un sentimiento antes de guardar.")
    else:
        path = GOLD_LABELS_REVIEW_PATH if in_review[pos] else GOLD_LABELS_PATH
        save_label(row["review_id"], sentiment, topics, unsure, path)
        done[pos] = True
        st.session_state.pos = next_pending(pos)
        st.rerun()

back, forward, pending = st.columns(3)
if back.button("← Anterior", disabled=pos == 0, width="stretch"):
    st.session_state.pos = pos - 1
    st.rerun()
if forward.button("Siguiente →", disabled=pos == len(sample) - 1, width="stretch"):
    st.session_state.pos = pos + 1
    st.rerun()
if pending.button("Ir a la pendiente", disabled=bool(done.all()), width="stretch"):
    st.session_state.pos = next_pending()
    st.rerun()

with st.form("jump", border=False, clear_on_submit=True):
    target = st.number_input("Ir a la reseña número", 1, len(sample), value=None, step=1)
    if st.form_submit_button("Ir") and target:
        st.session_state.pos = int(target) - 1
        st.rerun()
