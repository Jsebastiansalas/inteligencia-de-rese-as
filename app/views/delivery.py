import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.common import (
    DELIVERY_ORDER,
    INK,
    INK_SOFT,
    bars,
    facts,
    header,
    late_share,
    load,
    number,
    panel,
    percent,
    rate_table,
    rates,
    show,
    style,
)

MIN_REVIEWS = 100

cube = load("cube")
header(
    "Cómo influye la entrega en las reseñas",
    "Filtra por fecha, estado o categoría para ver dónde se concentran los retrasos.",
)
first, last = cube["fecha"].min().date(), cube["fecha"].max().date()

a, b, c = st.columns(3)
dates = a.date_input("Fechas", (first, last), first, last, format="DD/MM/YYYY")
states = b.multiselect("Estado del cliente", sorted(cube["estado"].unique()), placeholder="Todos")
categories = c.multiselect("Categoría", sorted(cube["categoria"].unique()), placeholder="Todas")

if len(dates) == 2:
    cube = cube[cube["fecha"].dt.date.between(*dates)]
else:
    st.info("Elige también la fecha final. Mientras tanto se muestran todas las fechas.")
if states:
    cube = cube[cube["estado"].isin(states)]
if categories:
    cube = cube[cube["categoria"].isin(categories)]
if cube.empty:
    st.warning("No hay reseñas con estos filtros.")
    st.stop()

total, share = cube["reseñas"].sum(), late_share(cube)
facts([
    ("Malas reseñas", percent(cube["malas"].sum() / total), "contando los pedidos que no llegaron"),
    ("Entregados tarde", "sin datos" if pd.isna(share) else percent(share), "de los que llegaron"),
    ("Reseñas", number(total), "con los filtros elegidos"),
])

with panel("delivery"):
    st.header("Porcentaje de malas reseñas según cómo llegó el pedido", anchor=False)
    by_delivery = rates(cube, "entrega")
    groups = [g for g in DELIVERY_ORDER if g in by_delivery.index]
    by_delivery = by_delivery.loc[groups]
    show(bars(by_delivery, 230, horizontal=True, bad=tuple(DELIVERY_ORDER[1:])), rate_table(by_delivery, "Entrega"))

by_state = rates(cube, "estado")
by_state["tarde"] = pd.Series({state: late_share(group) for state, group in cube.groupby("estado")})
by_state = by_state[by_state["reseñas"] >= MIN_REVIEWS]

left, right = st.columns(2, gap="medium")
with left, panel("states", stretch=True):
    st.header("¿Los estados con más retrasos tienen más malas reseñas?", anchor=False)
    if by_state.empty:
        st.info(f"Ningún estado tiene {MIN_REVIEWS} reseñas con estos filtros.")
    else:
        # Solo se nombran los más altos y los dos con más reseñas; el resto, al pasar el ratón
        named = {*by_state["tasa"].nlargest(6).index, *by_state["reseñas"].nlargest(2).index}
        fig = go.Figure(go.Scatter(
            x=by_state["tarde"], y=by_state["tasa"], mode="markers+text", hovertext=by_state.index,
            text=[s if s in named else "" for s in by_state.index],
            textposition="top center", textfont={"color": INK_SOFT, "size": 11},
            marker={"color": INK, "size": 11, "line": {"color": "white", "width": 2}},
            customdata=[number(n) for n in by_state["reseñas"]],
            hovertemplate="<b>%{hovertext}</b><br>Tarde: %{x:.1%}<br>Malas: %{y:.1%}<br>"
            "%{customdata} reseñas<extra></extra>",
        ))
        style(fig, 420)
        fig.update_xaxes(title={"text": "Pedidos entregados tarde", "standoff": 15}, tickformat=".0%", rangemode="tozero")
        fig.update_yaxes(title={"text": "Malas reseñas", "standoff": 15}, tickformat=".0%", rangemode="tozero")
        table = by_state.sort_values("tasa", ascending=False)
        late = ["sin datos" if pd.isna(v) else percent(v) for v in table["tarde"]]
        show(fig, rate_table(table, "Estado").assign(**{"Entregados tarde": late}))
        st.caption(f"Cada punto es un estado de Brasil con al menos {MIN_REVIEWS} reseñas.")

with right, panel("categories", stretch=True):
    st.header("Categorías con más malas reseñas", anchor=False)
    by_category = rates(cube, "categoria").drop("sin categoría", errors="ignore")
    by_category = by_category[by_category["reseñas"] >= MIN_REVIEWS]
    if by_category.empty:
        st.info(f"Ninguna categoría tiene {MIN_REVIEWS} reseñas con estos filtros.")
    else:
        worst = by_category.sort_values("tasa", ascending=False).head(12)
        show(bars(worst, 420, horizontal=True), rate_table(worst, "Categoría"))
        st.caption(f"Categorías con al menos {MIN_REVIEWS} reseñas (nombres originales en inglés).")
