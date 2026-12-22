import streamlit as st

from app.common import load, number, percent

sellers, cube = load("sellers"), load("cube")
flagged = sellers[sellers["destaca"]]
overall = cube["malas"].sum() / cube["reseñas"].sum()

st.markdown(
    f"Vendedores que reciben **claramente más malas reseñas que la media** ({percent(overall)}). "
    "El orden es por exceso: cuántas malas reseñas tienen por encima de las esperables."
)

columns = st.columns(3)
columns[0].metric("Vendedores por revisar", number(len(flagged)), border=True)
columns[1].metric(
    "De todas las reseñas", percent(flagged["reseñas"].sum() / cube["reseñas"].sum()), border=True
)
columns[2].metric(
    "De todas las malas reseñas", percent(flagged["negativas"].sum() / cube["malas"].sum()), border=True
)

a, b = st.columns(2)
states = a.multiselect("Estado del vendedor", sorted(sellers["estado"].unique()), placeholder="Todos")
everyone = b.toggle("Mostrar también los que no destacan")

table = sellers if everyone else flagged
if states:
    table = table[table["estado"].isin(states)]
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
