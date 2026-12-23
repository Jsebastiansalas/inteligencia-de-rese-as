"""Dashboard de reseñas. Lee los archivos de app/data (los crea src.insights.export).

Uso:
    streamlit run app/dashboard.py
"""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

st.set_page_config(page_title="Inteligencia de reseñas", page_icon=":material/reviews:", layout="wide")

from app.common import CSS

st.html(CSS)
page = st.navigation({
    "Qué está pasando": [
        st.Page("views/summary.py", title="Resumen", icon=":material/home:", default=True),
        st.Page("views/problems.py", title="Problemas", icon=":material/forum:"),
        st.Page("views/explorer.py", title="Reseñas", icon=":material/search:"),
    ],
    "Dónde actuar": [
        st.Page("views/delivery.py", title="Entregas", icon=":material/local_shipping:"),
        st.Page("views/sellers.py", title="Vendedores", icon=":material/storefront:"),
        st.Page("views/alerts.py", title="Alertas", icon=":material/notifications:"),
    ],
    "El clasificador": [
        st.Page("views/quality.py", title="Calidad del modelo", icon=":material/fact_check:"),
        st.Page("views/demo.py", title="Demo en vivo", icon=":material/edit_note:"),
    ],
})
page.run()
st.caption(
    "Datos: Brazilian E-Commerce Public Dataset by Olist (CC BY-NC-SA 4.0), 2016–2018. "
    "Mala reseña = 1 o 2 estrellas."
)
