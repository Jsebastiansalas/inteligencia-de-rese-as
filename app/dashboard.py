"""Dashboard de reseñas. Lee los archivos de app/data (los crea src.insights.export).

Uso:
    streamlit run app/dashboard.py
"""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.common import CSS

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
# Streamlit declara la página en inglés y un lector de pantalla la leería con esa voz
st.html("<script>document.documentElement.lang = 'es'</script>", unsafe_allow_javascript=True)
page.run()
with st.container(key="gap-footer"):
    st.caption(
        "Datos: Brazilian E-Commerce Public Dataset by Olist (CC BY-NC-SA 4.0), 2016 a 2018. "
        "Una mala reseña tiene 1 o 2 estrellas."
    )
