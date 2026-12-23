"""Dashboard de reseñas. Lee los archivos de app/data (los crea src.insights.export).

Uso:
    streamlit run app/dashboard.py
"""

import sys
import time
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.common import CSS, SCRIPT

page = st.navigation([
    st.Page("views/summary.py", title="Resumen", default=True),
    st.Page("views/problems.py", title="Problemas"),
    st.Page("views/explorer.py", title="Reseñas"),
    st.Page("views/delivery.py", title="Entregas"),
    st.Page("views/sellers.py", title="Vendedores"),
    st.Page("views/alerts.py", title="Alertas"),
    st.Page("views/quality.py", title="Calidad del modelo"),
    st.Page("views/demo.py", title="Demo en vivo"),
], position="top")
st.set_page_config(
    page_title=f"{page.title}, Inteligencia de reseñas", page_icon=":material/reviews:", layout="wide",
    initial_sidebar_state="collapsed",
)
st.html(CSS)
st.html(f"<script>{SCRIPT.read_text(encoding='utf-8')}</script>", unsafe_allow_javascript=True)
if "styled" not in st.session_state:
    # Solo al abrir la web: da tiempo a que lleguen los estilos antes que el contenido, y así no salta
    st.session_state["styled"] = True
    time.sleep(0.3)
page.run()
with st.container(key="gap-footer"):
    st.html(
        '<footer class="soft">Datos: Brazilian E-Commerce Public Dataset by Olist (CC BY-NC-SA 4.0), 2016 a '
        "2018. Una mala reseña tiene 1 o 2 estrellas.</footer>"
    )
