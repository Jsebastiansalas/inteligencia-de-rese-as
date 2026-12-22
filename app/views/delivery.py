import plotly.graph_objects as go
import streamlit as st

from app.common import (
    BLUE,
    DELIVERY_ORDER,
    INK_SOFT,
    LATE,
    bars,
    load,
    number,
    percent,
    rates,
    show,
    style,
)

MIN_REVIEWS = 100

cube = load("cube")
first, last = cube["semana"].min().date(), cube["semana"].max().date()

a, b, c = st.columns(3)
dates = a.date_input("Fechas", (first, last), first, last, format="DD/MM/YYYY")
states = b.multiselect("Estado del cliente", sorted(cube["estado"].unique()), placeholder="Todos")
categories = c.multiselect("Categoría", sorted(cube["categoria"].unique()), placeholder="Todas")

if len(dates) == 2:
    cube = cube[cube["semana"].dt.date.between(*dates)]
if states:
    cube = cube[cube["estado"].isin(states)]
if categories:
    cube = cube[cube["categoria"].isin(categories)]
if cube.empty:
    st.warning("No hay reseñas con estos filtros.")
    st.stop()

total, late = cube["reseñas"].sum(), cube[cube["entrega"].isin(LATE)]
columns = st.columns(3)
columns[0].metric("Reseñas", number(total), border=True)
columns[1].metric("Malas reseñas", percent(cube["malas"].sum() / total), border=True)
columns[2].metric("Entregados tarde", percent(late["reseñas"].sum() / total), border=True)

st.subheader("Malas reseñas según la entrega")
by_delivery = rates(cube, "entrega")
show(bars(by_delivery.loc[[g for g in DELIVERY_ORDER if g in by_delivery.index]], 300))

by_state = rates(cube, "estado")
by_state["tarde"] = (late.groupby("estado")["reseñas"].sum() / by_state["reseñas"]).fillna(0)
by_state = by_state[by_state["reseñas"] >= MIN_REVIEWS]

left, right = st.columns(2, gap="large")
with left:
    st.subheader("Más retrasos, más malas reseñas")
    if by_state.empty:
        st.info(f"Ningún estado tiene {MIN_REVIEWS} reseñas con estos filtros.")
    else:
        # Solo se nombran los más altos y los dos con más reseñas; el resto, al pasar el ratón
        named = {*by_state["tasa"].nlargest(6).index, *by_state["reseñas"].nlargest(2).index}
        fig = go.Figure(go.Scatter(
            x=by_state["tarde"], y=by_state["tasa"], mode="markers+text", hovertext=by_state.index,
            text=[s if s in named else "" for s in by_state.index],
            textposition="top center", textfont={"color": INK_SOFT, "size": 11},
            marker={"color": BLUE, "size": 10, "line": {"color": "white", "width": 2}},
            customdata=[number(n) for n in by_state["reseñas"]],
            hovertemplate="<b>%{hovertext}</b><br>Tarde: %{x:.1%}<br>Malas: %{y:.1%}<br>"
            "%{customdata} reseñas<extra></extra>",
        ))
        style(fig, 420)
        fig.update_xaxes(title={"text": "Pedidos entregados tarde", "standoff": 15}, tickformat=".0%", rangemode="tozero")
        fig.update_yaxes(title={"text": "Malas reseñas", "standoff": 15}, tickformat=".0%", rangemode="tozero")
        show(fig)
        st.caption(f"Cada punto es un estado de Brasil con al menos {MIN_REVIEWS} reseñas.")

with right:
    st.subheader("Categorías con más malas reseñas")
    by_category = rates(cube, "categoria").drop("sin categoría", errors="ignore")
    by_category = by_category[by_category["reseñas"] >= MIN_REVIEWS]
    if by_category.empty:
        st.info(f"Ninguna categoría tiene {MIN_REVIEWS} reseñas con estos filtros.")
    else:
        show(bars(by_category.sort_values("tasa", ascending=False).head(12), 420, horizontal=True))
        st.caption(f"Categorías con al menos {MIN_REVIEWS} reseñas (nombres originales en inglés).")
