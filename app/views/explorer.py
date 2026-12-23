import unicodedata

import streamlit as st

from app.common import SEVERITY, header, load, number, panel, stars
from src.classify.taxonomy import TAXONOMY

PER_PAGE = 10
NAMES = {topic: name for topic, (name, _) in TAXONOMY.items()}


def plain(text: str) -> str:
    """Minúsculas y sin tildes, para que la búsqueda no dependa de ellas."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


examples = load("examples").sample(frac=1, random_state=0)  # mezcla los problemas
header(
    "Lo que escriben los clientes",
    "Reseñas reales en portugués, con el resumen en español y los problemas que detectó Gemini.",
)
st.caption(
    f"Selección de {number(len(examples))} quejas. Se dejaron fuera las que podrían identificar a "
    "alguien. Olist cambió los nombres de las tiendas por casas de Juego de Tronos (lannister, stark…)."
)

a, b, c = st.columns([2, 1, 1])
search = a.text_input("Buscar en el original o en el resumen", placeholder="Ej.: reembolso, correios")
topic = b.selectbox("Problema", list(NAMES), index=None, format_func=NAMES.get, placeholder="Todos")
severity = c.selectbox(
    "Gravedad", [3, 2, 1], index=None, format_func=lambda s: SEVERITY[s], placeholder="Todas"
)

if topic:
    examples = examples[examples["topics"].map(lambda topics: topic in topics)]
if severity:
    examples = examples[examples["severity"] == severity]
if search.strip():
    both = (examples["summary_es"] + " " + examples["text"]).map(plain)
    examples = examples[both.str.contains(plain(search.strip()), regex=False)]
if examples.empty:
    st.info("Ninguna reseña coincide con la búsqueda.")
    st.stop()

pages = -(-len(examples) // PER_PAGE)
left, right = st.columns([3, 1], vertical_alignment="bottom")
# La clave cambia con los filtros: así cada búsqueda empieza en la primera página
page = right.number_input("Página", 1, pages, key=f"page-{search}-{topic}-{severity}")
left.caption(f"{number(len(examples))} reseñas, página {page} de {pages}")

for row in examples.iloc[(page - 1) * PER_PAGE : page * PER_PAGE].itertuples():
    with panel(f"review-{row.Index}"):
        with st.container(horizontal=True, vertical_alignment="center"):
            stars(row.review_score)
            for name in row.topics:
                st.badge(NAMES[name], color="blue")
            st.badge(f"Gravedad: {SEVERITY[row.severity].lower()}", color="red" if row.severity == 3 else "gray")
        # st.text y no markdown: es texto de clientes y puede llevar símbolos
        with st.container(key=f"summary-{row.Index}"):
            st.text(row.summary_es)
        st.caption("Original en portugués")
        st.text(row.text)
        st.caption(
            f"{row.semana:%m/%Y}, {row.estado}. Categoría: {row.categoria}. Entrega: {row.entrega.lower()}."
        )
