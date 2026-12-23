import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.common import (
    LEGEND,
    SERIES,
    bars,
    facts,
    header,
    load,
    number,
    panel,
    percent,
    show,
    style,
)
from src.classify.taxonomy import TAXONOMY
from src.insights.problems import rank_problems, rate_over_time

MIN_COMPLAINTS = 100

complaints, cube = load("complaints"), load("cube")
weight = complaints["peso"].iloc[0]

header("De qué se quejan los clientes", "Los problemas que cuentan en sus reseñas, por orden de prioridad.")
st.caption(
    f"**Resultados orientativos.** Gemini clasificó {number(len(complaints))} quejas, una muestra al "
    f"azar de {number(len(complaints) * weight)}. El modelo no siempre acierta."
)
st.page_link("views/quality.py", label="Ver cuánto acierta el modelo")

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
facts([
    ("Problema prioritario", first, f"está en el {percent(ranking['cuota'].iloc[0], 0)} de las quejas"),
    ("Quejas analizadas", number(len(complaints)), "con los filtros elegidos"),
    ("Quejas con varios problemas", percent((complaints["topics"].map(len) > 1).mean(), 0), "cuentan dos o más"),
])

left, right = st.columns(2, gap="medium")
with left, panel("share", stretch=True):
    st.header("Qué parte de las quejas menciona cada problema", anchor=False)
    share = ranking.rename(columns={"cuota": "tasa", "quejas": "reseñas"})
    show(bars(share, 380, horizontal=True, what="de las quejas", bad=(first,)))
with right, panel("late", stretch=True):
    st.header("Cuántos de esos pedidos no llegaron a tiempo", anchor=False)
    late = ranking.rename(columns={"no_a_tiempo": "tasa", "quejas": "reseñas"})
    show(bars(late, 380, horizontal=True, what="no llegó a tiempo"))
st.caption(
    "De mayor a menor prioridad (parte de las quejas × gravedad media). Una queja puede tener varios "
    "problemas. La gráfica derecha usa las fechas de entrega, que Gemini no vio: sirve para comprobar "
    "que las categorías tienen sentido."
)

with panel("trend"):
    st.header("Cómo evoluciona cada problema", anchor=False)
    # En orden fijo: si dependiera de los filtros, la selección se perdería al cambiarlos
    names = {name: topic for topic, (name, _) in TAXONOMY.items()}
    chosen = st.multiselect(
        "Problemas (hasta 3)", list(names), default=["No recibido", "Producto equivocado"], max_selections=3
    )
    if chosen:
        weekly = cube.groupby("semana")["reseñas"].sum()
        fig = go.Figure()
        data = {}
        for name, (color, dash, symbol) in zip(chosen, SERIES, strict=False):
            rate = rate_over_time(complaints, weekly, names[name])
            rate = rate[rate["total"] >= 1000]
            labels = [f"T{p.quarter} {p.year}" for p in rate.index]
            data[name] = pd.Series([number(v, 1) for v in rate["tasa"]], index=labels)
            fig.add_scatter(
                x=labels, y=rate["tasa"], name=name, mode="lines+markers",
                line={"color": color, "width": 2.5, "dash": dash}, marker={"size": 10, "symbol": symbol},
                error_y={"array": rate["margen"].fillna(0), "color": color, "thickness": 1, "width": 3},
                hovertemplate="%{y:.1f} por cada 100 reseñas",
            )
        if fig.data and len(fig.data[0].x):
            style(fig, 380, hovermode="x unified", showlegend=True, legend=LEGEND)
            fig.update_xaxes(showgrid=False)
            fig.update_yaxes(rangemode="tozero", title={"text": "Quejas por cada 100 reseñas", "standoff": 15})
            show(fig, pd.DataFrame(data).rename_axis("Trimestre"))
            st.caption("Las barras verticales son el margen de error por trabajar con una muestra.")
        else:
            st.info("Ningún trimestre tiene 1.000 reseñas con estos filtros.")

st.header("Todas las cifras", anchor=False)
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
