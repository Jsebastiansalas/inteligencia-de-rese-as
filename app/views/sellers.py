import plotly.graph_objects as go
import streamlit as st

from app.common import (
    INK_SOFT,
    LEGEND,
    RED,
    SOFT_MARK,
    facts,
    header,
    load,
    number,
    panel,
    percent,
    show,
    style,
)

sellers, cube = load("sellers"), load("cube")
flagged = sellers[sellers["destaca"]]
overall = cube["malas"].sum() / cube["reseñas"].sum()

share_bad = flagged["negativas"].sum() / cube["malas"].sum()
header(
    f"{len(flagged)} vendedores reciben el {percent(share_bad, 0)} de las malas reseñas",
    f"Son los que están claramente por encima de la media ({percent(overall)}). Conviene hablar "
    "primero con ellos.",
)
facts([
    ("Vendedores por revisar", number(len(flagged)), f"de {number(len(sellers))} con 30 reseñas o más"),
    ("De todas las reseñas", percent(flagged["reseñas"].sum() / cube["reseñas"].sum()), "las reciben ellos"),
    ("De todas las malas reseñas", percent(share_bad), "también son suyas"),
])

a, b = st.columns(2, vertical_alignment="center")
states = a.multiselect("Estado del vendedor", sorted(sellers["estado"].unique()), placeholder="Todos")
everyone = b.toggle("Mostrar también los que no destacan")

if states:
    sellers, flagged = (t[t["estado"].isin(states)] for t in (sellers, flagged))

with panel("map"):
    st.header("Quiénes se alejan de la media", anchor=False)
    fig = go.Figure()
    for name, group, color, size, symbol in [
        ("Dentro de lo normal", sellers[~sellers["destaca"]], SOFT_MARK, 7, "circle"),
        ("Por revisar", flagged, RED, 12, "diamond"),
    ]:
        fig.add_scatter(
            x=group["reseñas"], y=group["tasa_ajustada"], name=name, mode="markers",
            marker={"color": color, "size": size, "symbol": symbol, "line": {"color": "white", "width": 1}},
            customdata=list(zip(group["seller_id"].str[:8], group["estado"], group["negativas"], strict=True)),
            hovertemplate="<b>%{customdata[0]}</b> (%{customdata[1]})<br>%{y:.0%} de malas reseñas<br>"
            "%{customdata[2]} malas de %{x}<extra></extra>",
        )
    fig.add_hline(y=overall, line={"color": INK_SOFT, "width": 1, "dash": "dash"},
                  name=f"Media: {percent(overall)}", showlegend=True)
    style(fig, 420, legend=LEGEND)
    fig.update_xaxes(type="log", tickvals=[30, 100, 300, 1000], title={"text": "Reseñas recibidas", "standoff": 15})
    fig.update_yaxes(tickformat=".0%", rangemode="tozero", title={"text": "Malas reseñas (ajustado)", "standoff": 15})
    show(fig)
    st.caption("Cada punto es un vendedor. Más a la derecha, más reseñas; más arriba, peor valorado.")

st.header("La lista, de mayor a menor exceso", anchor=False)
table = sellers if everyone else flagged
rate_columns = ["tasa_ajustada", "tasa_a_tiempo", "tasa_tarde"]
view = table[["seller_id", "estado", "reseñas", "negativas", "exceso", *rate_columns]].copy()
view["seller_id"] = view["seller_id"].str[:8]
view[rate_columns] *= 100

rate = st.column_config.NumberColumn
st.dataframe(
    view, hide_index=True, height=460,
    column_config={
        "seller_id": "Vendedor", "estado": "Estado", "reseñas": "Reseñas", "negativas": "Malas",
        "exceso": rate("Exceso", format="%.0f", help="Malas reseñas por encima de las esperables"),
        "tasa_ajustada": st.column_config.ProgressColumn(
            "% malas (ajustado)", format="%.0f %%", min_value=0, max_value=100,
            help="Se acerca a la media cuando hay pocas reseñas",
        ),
        "tasa_a_tiempo": rate("% malas si llega a tiempo", format="%.0f %%"),
        "tasa_tarde": rate("% entregado tarde", format="%.0f %%"),
    },
)
st.caption(
    "Solo vendedores con 30 reseñas o más. Si el porcentaje es alto incluso cuando el pedido llega a "
    "tiempo, el problema no es solo la entrega."
)
