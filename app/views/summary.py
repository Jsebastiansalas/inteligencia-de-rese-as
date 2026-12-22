import streamlit as st

from app.common import DELIVERY_ORDER, LATE, bars, load, number, percent, rates, show

cube, sellers, effects = load("cube"), load("sellers"), load("effects")
total = cube["reseñas"].sum()
late_share = cube.loc[cube["entrega"].isin(LATE), "reseñas"].sum() / total
flagged = sellers[sellers["destaca"]]

st.markdown("Qué hace que los clientes dejen malas reseñas y por dónde empezar a arreglarlo.")

columns = st.columns(4)
columns[0].metric("Nota media", number(cube["suma_notas"].sum() / total, 2), border=True)
columns[1].metric("Malas reseñas", percent(cube["malas"].sum() / total), border=True)
columns[2].metric("Pedidos entregados tarde", percent(late_share), border=True)
columns[3].metric("Vendedores por revisar", number(len(flagged)), border=True)

bad = effects[effects["medida"] == "malas"].set_index("delay_group")
note = effects[effects["medida"] == "nota"].set_index("delay_group")
long_delay = LATE[1]
after = bad["media"].iloc[0] - bad.loc[long_delay, "cuota"] * bad.loc[long_delay, "efecto"]
st.info(
    f"**Prioridad: evitar los retrasos de más de 7 días.** Son el "
    f"{percent(bad.loc[long_delay, 'cuota'])} de los pedidos entregados. Si llegaran a tiempo, las "
    f"malas reseñas entre los entregados bajarían del {percent(bad['media'].iloc[0])} al {percent(after)}.",
    icon=":material/flag:",
)

left, right = st.columns(2, gap="large")
with left:
    st.subheader("Malas reseñas según la entrega")
    show(bars(rates(cube, "entrega").loc[DELIVERY_ORDER], 300, horizontal=True))

with right:
    st.subheader("¿Y si se evitan retrasos?")
    long_avoided = st.slider("Retrasos de más de 7 días que se evitan", 0, 100, 50, 5, format="%d %%")
    short_avoided = st.slider("Retrasos de 1 a 7 días que se evitan", 0, 100, 0, 5, format="%d %%")
    avoided = {LATE[0]: short_avoided / 100, LATE[1]: long_avoided / 100}
    changes = {
        name: -sum(share * table.loc[g, "cuota"] * table.loc[g, "efecto"] for g, share in avoided.items())
        for name, table in {"bad": bad, "note": note}.items()
    }
    a, b = st.columns(2)
    a.metric(
        "Malas reseñas", percent(bad["media"].iloc[0] + changes["bad"]),
        f"{number(100 * changes['bad'], 1)} puntos", delta_color="inverse", border=True,
    )
    b.metric(
        "Nota media", number(note["media"].iloc[0] + changes["note"], 2),
        f"{number(changes['note'], 2)}", border=True,
    )
    st.caption(
        "Solo pedidos entregados: por eso el punto de partida es menor que el general. Es una estimación que compara pedidos parecidos (categoría, estado, "
        "mes, precio y flete), no un experimento."
    )
