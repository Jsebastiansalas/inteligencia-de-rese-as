import plotly.graph_objects as go
import streamlit as st

from app.common import AQUA, BLUE, ORANGE, bars, load, number, percent, show, style
from src.insights.problems import rank_problems, rate_over_time

MIN_COMPLAINTS = 100

complaints, cube = load("complaints"), load("cube")
weight = complaints["peso"].iloc[0]

st.markdown("De qué se quejan los clientes, según lo que escriben.")
st.warning(
    f"**Resultados orientativos.** Gemini clasificó {number(len(complaints))} quejas, una muestra al "
    f"azar de {number(len(complaints) * weight)}. El modelo no siempre acierta: mira la página Calidad del modelo.",
    icon=":material/science:",
)

a, b = st.columns(2)
states = a.multiselect("Estado del cliente", sorted(cube["estado"].unique()), placeholder="Todos")
categories = b.multiselect("Categoría", sorted(cube["categoria"].unique()), placeholder="Todas")
for column, chosen in {"estado": states, "categoria": categories}.items():
    if chosen:
        complaints = complaints[complaints[column].isin(chosen)]
        cube = cube[cube[column].isin(chosen)]
if len(complaints) < MIN_COMPLAINTS:
    st.info(f"Solo hay {len(complaints)} quejas con estos filtros. Hacen falta {MIN_COMPLAINTS}.")
    st.stop()

ranking = rank_problems(complaints).set_index("problema")
first = ranking.index[0]
columns = st.columns(3)
columns[0].metric("Quejas analizadas", number(len(complaints)), border=True)
columns[1].metric("Problema prioritario", first, border=True)
columns[2].metric(
    "Quejas con varios problemas", percent((complaints["topics"].map(len) > 1).mean(), 0), border=True
)

left, right = st.columns(2, gap="large")
with left:
    st.subheader("Qué parte de las quejas")
    share = ranking.rename(columns={"cuota": "tasa", "quejas": "reseñas"})
    show(bars(share, 380, horizontal=True, what="de las quejas"))
with right:
    st.subheader("Pedidos que no llegaron a tiempo")
    late = ranking.rename(columns={"no_a_tiempo": "tasa", "quejas": "reseñas"})
    show(bars(late, 380, horizontal=True, what="no llegó a tiempo"))
st.caption(
    "De mayor a menor prioridad (parte de las quejas × gravedad media). Una queja puede tener varios "
    "problemas. La gráfica derecha usa las fechas de entrega, que Gemini no vio: sirve para comprobar "
    "que las categorías tienen sentido."
)

st.subheader("Cómo evoluciona cada problema")
names = {row["problema"]: topic for topic, row in rank_problems(complaints).iterrows()}
default = [n for n in ["No recibido", "Producto equivocado"] if n in names]
chosen = st.multiselect("Problemas (hasta 3)", list(names), default=default, max_selections=3)
if chosen:
    weekly = cube.groupby("semana")["reseñas"].sum()
    fig = go.Figure()
    for name, color in zip(chosen, [BLUE, ORANGE, AQUA]):
        rate = rate_over_time(complaints, weekly, names[name])
        rate = rate[rate["total"] >= 1000]
        labels = [f"T{p.quarter} {p.year}" for p in rate.index]
        fig.add_scatter(
            x=labels, y=rate["tasa"], name=name, mode="lines+markers",
            line={"color": color, "width": 2}, marker={"size": 8},
            error_y={"array": rate["margen"].fillna(0), "color": color, "thickness": 1, "width": 3},
            hovertemplate="%{y:.1f} por cada 100 reseñas",
        )
    if fig.data and len(fig.data[0].x):
        style(fig, 380, hovermode="x unified", showlegend=True,
              legend={"orientation": "h", "y": 1.12, "x": 0})
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(rangemode="tozero", title={"text": "Quejas por cada 100 reseñas", "standoff": 15})
        show(fig)
        st.caption("Las barras verticales son el margen de error por trabajar con una muestra.")
    else:
        st.info("Ningún trimestre tiene 1.000 reseñas con estos filtros.")

st.subheader("Detalle")
table = ranking[["quejas", "cuota", "margen", "gravedad", "no_a_tiempo"]].reset_index()
table[["cuota", "margen", "no_a_tiempo"]] *= 100
column = st.column_config.NumberColumn
st.dataframe(table, hide_index=True, column_config={
    "problema": "Problema", "quejas": "Quejas en la muestra",
    "cuota": column("% de las quejas", format="%.1f %%"),
    "margen": column("Margen (±)", format="%.1f"),
    "gravedad": column("Gravedad (1 a 3)", format="%.1f", help="La estima Gemini"),
    "no_a_tiempo": column("% no a tiempo", format="%.0f %%"),
})
