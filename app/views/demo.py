import logging
import os

import streamlit as st
from dotenv import load_dotenv

from app.common import SEVERITY, header, number, panel
from app.live import (
    MAX_CHARS,
    MAX_OUTPUT_TOKENS,
    PER_VISIT,
    LimitReached,
    classify_one,
    shared_limit,
)
from src.classify.llm import MODELS, GeminiClient, RetryableError
from src.classify.taxonomy import TAXONOMY
from src.config import ROOT

SPEC = MODELS["flash-lite"]
SENTIMENT = {
    "negativo": (":material/thumb_down:", "red"),
    "neutro": (":material/thumbs_up_down:", "gray"),
    "positivo": (":material/thumb_up:", "gray"),
}
# Inventados: ninguno es de un cliente real
EXAMPLES = {
    "Varios problemas": "Comprei dois copos, chegou só um e ainda veio trincado. "
    "Já escrevi para a loja e ninguém responde.",
    "Elogio con un detalle": "Adorei a mochila, muito bonita! Só achei que demorou um pouco para chegar.",
    "En español": "Pedí una lámpara negra y me llegó una blanca. Quiero cambiarla.",
}

header(
    "Prueba el clasificador con tu propia reseña",
    "Escribe lo que diría un cliente y Gemini lo clasifica al momento, con las mismas instrucciones "
    "que usó para las quejas de este estudio."
)
load_dotenv(ROOT / ".env")
if not os.getenv("GEMINI_API_KEY"):
    st.info("La demo no está disponible ahora. Mientras tanto, puedes ver reseñas ya clasificadas.")
    st.page_link("views/explorer.py", label="Ver las reseñas clasificadas")
    st.stop()

state = st.session_state
used = state.setdefault("demo_used", 0)


def use_example(text: str) -> None:
    state["demo_text"] = text


st.caption("Prueba con un ejemplo:")
with st.container(horizontal=True):
    for name, example in EXAMPLES.items():
        st.button(name, on_click=use_example, args=(example,))

with st.form("demo", border=False):
    text = st.text_area(
        "Reseña, en portugués o en español", key="demo_text", max_chars=MAX_CHARS, height=120
    )
    st.caption(
        "El texto se envía a Google Gemini, que puede usarlo para mejorar sus servicios: no escribas "
        "datos personales. Esta página no lo guarda."
    )
    sent = st.form_submit_button("Clasificar", type="primary", disabled=used >= PER_VISIT)

if used >= PER_VISIT and not sent:
    st.info(f"Ya usaste las {PER_VISIT} pruebas de esta visita. ¡Gracias por probarla!")

if sent:
    state.pop("demo_result", None)
    if not text.strip():
        st.warning("Escribe una reseña o elige un ejemplo.")
        st.stop()
    state["demo_used"] += 1
    try:
        with st.spinner("Clasificando…"):
            client = GeminiClient(SPEC, timeout=20, max_output_tokens=MAX_OUTPUT_TOKENS)
            state["demo_result"] = classify_one(text, client, SPEC, shared_limit())
    except LimitReached as limit:
        when = "Espera un minuto" if str(limit) == "minuto" else "Vuelve mañana"
        st.warning(f"La demo llegó a su límite de uso por {limit}. {when} y prueba otra vez.")
    except RetryableError:
        st.warning("Gemini está saturado en este momento. Prueba otra vez en un minuto.")
    except Exception as error:  # noqa: BLE001
        # Sin detalles en pantalla ni texto del visitante en el registro
        logging.getLogger(__name__).error("Falló la demo: %s", type(error).__name__)
        st.error("No se pudo clasificar la reseña. Prueba más tarde.")

if result := state.get("demo_result"):
    label = result.label
    with panel("result"):
        st.header("Lo que entendió Gemini", anchor=False)
        st.caption("Reseña")
        st.text(result.text)
        st.caption("Resumen")
        st.text(label.summary_es)
        a, b, c = st.columns([1, 2, 1])
        a.caption("Sentimiento")
        icon, color = SENTIMENT[label.sentiment]
        a.badge(label.sentiment.capitalize(), icon=icon, color=color)
        b.caption("Problemas")
        with b.container(horizontal=True):
            for topic in dict.fromkeys(label.topics):
                st.badge(TAXONOMY[topic][0], color="gray")
            if not label.topics:
                st.badge("Ninguno", color="gray")
        c.caption("Gravedad")
        c.badge(SEVERITY[label.severity], color="red" if label.severity == 3 else "gray")
        st.caption(
            f"Respondió en {number(result.seconds, 1)} s y costaría {number(result.usd, 5)} USD en el "
            f"nivel de pago ({SPEC.model_id})."
        )
    st.caption("Puede equivocarse.")
    st.page_link("views/quality.py", label="Ver cuánto acierta el modelo")
