"""Herramienta para etiquetar a mano las reseñas de prueba.

Uso:
    uv run --extra app streamlit run tools/labeling.py
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.classify.taxonomy import TAXONOMY
from src.config import GOLD_SAMPLE_PATH
from src.evaluate.labels import load_labels, save_label
from src.evaluate.metrics import SENTIMENTS

st.set_page_config(page_title="Etiquetar reseñas", page_icon="🏷️")

sample = pd.read_csv(GOLD_SAMPLE_PATH)
labels = load_labels().set_index("review_id")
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
    st.markdown(
        "**Juzga solo lo que dice el texto.** No se muestran las estrellas para no influirte.\n\n"
        "**Sentimiento**\n"
        "- *negativo*: predomina la queja\n"
        "- *neutro*: mezcla equilibrada, o no opina\n"
        "- *positivo*: predomina la satisfacción\n\n"
        "**Problemas**: marca todos los que mencione, aunque el tono sea positivo. "
        "Si no hay ninguno, déjalo vacío."
    )
    for name, definition in TAXONOMY.values():
        st.markdown(f"- **{name}**: {definition}")

st.progress(done.mean(), text=f"{done.sum()} de {len(sample)} etiquetadas")
if done.all():
    st.success("¡Terminaste! Todavía puedes revisar y corregir.")

pos = st.session_state.pos
row = sample.loc[pos]
previous = labels.loc[row["review_id"]] if done[pos] else None

st.caption(f"Reseña {pos + 1}" + (" · ya etiquetada" if done[pos] else ""))
with st.container(border=True):
    st.markdown("**Traducción**")
    st.text(row["translation_es"])
    st.markdown("**Original**")
    st.text(row["text"])

with st.form(f"form_{pos}", border=False):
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
        save_label(row["review_id"], sentiment, topics, unsure)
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
