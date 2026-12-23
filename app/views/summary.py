import plotly.graph_objects as go
import streamlit as st

from app.common import (
    DELIVERY_ORDER,
    LATE,
    RED,
    TEAL,
    bars,
    facts,
    header,
    load,
    number,
    panel,
    percent,
    rates,
    show,
    stars,
    style,
)

MIN_REVIEWS = 1000  # los primeros meses tienen muy pocas
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

cube, sellers, effects = load("cube"), load("sellers"), load("effects")
total = cube["reseñas"].sum()
late_share = cube.loc[cube["entrega"].isin(LATE), "reseñas"].sum() / total
flagged = sellers[sellers["destaca"]]

bad = effects[effects["medida"] == "malas"].set_index("delay_group")
note = effects[effects["medida"] == "nota"].set_index("delay_group")
long_delay = LATE[1]
start = bad["media"].iloc[0]
after = start - bad.loc[long_delay, "cuota"] * bad.loc[long_delay, "efecto"]

with panel("hero"):
    header(
        f"Evitar los retrasos de más de 7 días bajaría las malas reseñas del {percent(start)} al "
        f"{percent(after)}",
        f"Son solo el {percent(bad.loc[long_delay, 'cuota'])} de los pedidos entregados, pero es lo "
        "primero que conviene arreglar. Las dos peores rachas se ven en la gráfica.",
    )
    monthly = rates(cube.assign(mes=cube["semana"].dt.to_period("M").dt.start_time), "mes")
    monthly = monthly[monthly["reseñas"] >= MIN_REVIEWS]
    peaks = monthly["tasa"].nlargest(2)
    names = [f"{MONTHS[d.month - 1]} {d.year}" for d in monthly.index]
    fig = go.Figure(go.Scatter(
        x=monthly.index, y=monthly["tasa"], mode="lines", line={"color": TEAL, "width": 3},
        customdata=list(zip(names, [number(n) for n in monthly["reseñas"]], strict=True)),
        hovertemplate="<b>%{customdata[0]}</b><br>%{y:.1%} de malas reseñas<br>"
        "%{customdata[1]} reseñas<extra></extra>",
    ))
    fig.add_scatter(
        x=peaks.index, y=peaks, mode="markers+text", hoverinfo="skip",
        text=[f"{MONTHS[d.month - 1]} {d.year}: {percent(v)}" for d, v in peaks.items()],
        textposition=["top left" if d < peaks.index.max() else "top center" for d in peaks.index], textfont={"size": 14}, cliponaxis=False,
        marker={"color": RED, "size": 12, "line": {"color": "white", "width": 2}},
    )
    style(fig, 270, showlegend=False)
    ticks = monthly.index[monthly.index.month.isin([1, 7])]
    fig.update_xaxes(showgrid=False, tickvals=ticks, ticktext=[f"{MONTHS[d.month - 1]} {d.year}" for d in ticks])
    fig.update_yaxes(tickformat=".0%", range=[0, peaks.max() * 1.2], nticks=4)
    show(fig)
    st.caption(f"Porcentaje de malas reseñas por mes, en los meses con {number(MIN_REVIEWS)} reseñas o más.")

facts([
    ("Nota media", number(cube["suma_notas"].sum() / total, 2), f"en {number(total)} reseñas"),
    ("Malas reseñas", percent(cube["malas"].sum() / total), "con 1 o 2 estrellas"),
    ("Pedidos entregados tarde", percent(late_share), "después de la fecha prometida"),
    ("Vendedores por revisar", number(len(flagged)), f"de {number(sellers['seller_id'].nunique())} con 30 reseñas o más"),
], score=cube["suma_notas"].sum() / total)

left, right = st.columns(2, gap="medium")
with left, panel("delivery", stretch=True):
    by_delivery = rates(cube, "entrega").loc[DELIVERY_ORDER]
    st.subheader(
        f"Con más de 7 días de retraso, el {percent(by_delivery.loc[long_delay, 'tasa'], 0)} de las "
        "reseñas son malas", anchor=False,
    )
    show(bars(by_delivery, 330, horizontal=True, bad=tuple(DELIVERY_ORDER[1:])))
    st.caption("Porcentaje de malas reseñas según cómo llegó el pedido.")

with right, panel("what-if", stretch=True):
    st.subheader("¿Cuánto mejoraría si se evitan retrasos?", anchor=False)
    long_avoided = st.slider("Retrasos de más de 7 días que se evitan", 0, 100, 50, 5, format="%d %%")
    short_avoided = st.slider("Retrasos de 1 a 7 días que se evitan", 0, 100, 0, 5, format="%d %%")
    avoided = {LATE[0]: short_avoided / 100, LATE[1]: long_avoided / 100}
    changes = {
        name: -sum(share * table.loc[g, "cuota"] * table.loc[g, "efecto"] for g, share in avoided.items())
        for name, table in {"bad": bad, "note": note}.items()
    }
    a, b = st.columns(2)
    a.metric(
        "Malas reseñas", percent(start + changes["bad"]),
        f"{number(100 * changes['bad'], 1)} puntos", delta_color="inverse",
    )
    new_note = note["media"].iloc[0] + changes["note"]
    b.metric("Nota media", number(new_note, 2), f"{number(changes['note'], 2)}")
    with b:
        stars(new_note)
    st.caption(
        "Solo pedidos entregados: por eso el punto de partida es menor que el general. Es una "
        "estimación que compara pedidos parecidos (categoría, estado, mes, precio y flete), no un "
        "experimento."
    )
