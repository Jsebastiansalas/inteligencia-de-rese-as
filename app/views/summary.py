from html import escape

import pandas as pd
import streamlit as st

from app import graphics
from app.common import (
    DELIVERY_ORDER,
    LATE,
    header,
    load,
    month_name,
    number,
    percent,
    quote,
    rates,
    star_html,
    worst_streaks,
)

MIN_REVIEWS = 1000  # los primeros meses tienen muy pocas
HALVES = [1, 0.85]

cube, sellers, effects = load("cube"), load("sellers"), load("effects")
total, share_bad = cube["reseñas"].sum(), cube["malas"].sum() / cube["reseñas"].sum()
flagged = sellers[sellers["destaca"]]
short, long = LATE

bad = effects[effects["medida"] == "malas"].set_index("delay_group")
note = effects[effects["medida"] == "nota"].set_index("delay_group")
start = bad["media"].iloc[0]
gain = bad["cuota"] * bad["efecto"]  # lo que bajarían las malas reseñas sin los retrasos de cada grupo

monthly = rates(cube.assign(mes=cube["fecha"].dt.to_period("M").dt.start_time), "mes")
monthly = monthly[monthly["reseñas"] >= MIN_REVIEWS]
peaks = worst_streaks(monthly["tasa"]).sort_index()
rises = peaks - monthly["tasa"].shift(1)[peaks.index]
by_delivery = rates(cube, "entrega").loc[DELIVERY_ORDER]

with header(
    f"Evitar los retrasos de más de 7 días bajaría las malas reseñas del {percent(start)} al "
    f"{percent(start - gain[long])}",
    "El cálculo es sobre los pedidos entregados. La gráfica muestra las malas reseñas de cada mes, con las "
    "dos peores rachas en rojo.",
    home=True,
):
    graphics.draw(graphics.month_curve(monthly, peaks, share_bad), "curve")
with st.expander("Ver los datos de cada mes en una tabla"):
    st.table(pd.DataFrame({
        "Mes": [month_name(d).capitalize() for d in monthly.index],
        "Malas reseñas": [percent(v) for v in monthly["tasa"]],
        "Reseñas": [number(v) for v in monthly["reseñas"]],
    }).set_index("Mes"))

with st.container(key="gap-first"), st.container(key="first"):
    left, right = st.columns(HALVES, gap="large")
    with left:
        st.header("Primero, evitar los retrasos de más de 7 días", anchor=False)
        late_bad = bad.loc[long, "cuota"] * by_delivery.loc[long, "tasa"] / start
        st.html(
            f'<p class="lead">Son el {percent(bad.loc[long, "cuota"])} de los pedidos entregados y dejan el '
            f"{percent(late_bad)} de sus malas reseñas. Evitar los de 1 a 7 días afecta a más pedidos, el "
            f'{percent(bad.loc[short, "cuota"])}, y ayudaría menos: {number(100 * gain[short], 1)} puntos en '
            f"vez de {number(100 * gain[long], 1)}.</p>"
        )
    with right:
        st.html(
            graphics.delivery_share(by_delivery)
            + '<p class="soft">Porcentaje de malas reseñas según cómo llegó el pedido.</p>'
        )

with st.container(border=True, key="panel-what-if"), st.container(key="what-if"):
    left, right = st.columns(HALVES, gap="large")
    with left:
        st.subheader("Prueba cuánto bajarían", anchor=False)
        long_avoided = st.slider("Retrasos de más de 7 días que se evitan", 0, 100, 50, 5, format="%d %%")
        short_avoided = st.slider("Retrasos de 1 a 7 días que se evitan", 0, 100, 0, 5, format="%d %%")
    avoided = {short: short_avoided / 100, long: long_avoided / 100}
    less_bad = sum(part * gain[group] for group, part in avoided.items())
    note_today = note["media"].iloc[0]
    new_note = note_today - sum(
        part * note.loc[group, "cuota"] * note.loc[group, "efecto"] for group, part in avoided.items()
    )
    with right:
        # role="status": un lector de pantalla anuncia el resultado al mover un control
        st.html(
            f'<div role="status"><div class="result"><strong>{percent(start - less_bad)}</strong><p>de malas '
            f"reseñas en pedidos entregados, {number(100 * less_bad, 1)} puntos menos que hoy</p></div>"
            f"<p>La nota media pasaría de {number(note_today, 2)} a {number(new_note, 2)}.</p></div>"
            f'<p class="soft">Parte del {percent(start)} y no del {percent(share_bad)} general porque solo '
            "cuenta pedidos entregados. Es una estimación que compara pedidos parecidos (categoría, estado, "
            "mes, precio y flete), no un experimento.</p>"
        )

with st.container(key="gap-second"):
    left, right = st.columns(HALVES, gap="large")
    left.header(f"Después, revisar a {len(flagged)} vendedores", anchor=False)
    with right:
        st.html(
            f'<p class="lead">Reciben el {percent(flagged["negativas"].sum() / cube["malas"].sum(), 0)} de todas '
            f"las malas reseñas. Cada punto es uno de los {len(sellers)} vendedores con 30 reseñas o más; los "
            "rojos están claramente por encima de la media.</p>"
        )
        st.page_link("views/sellers.py", label="Ver la lista de vendedores")
    graphics.draw(graphics.seller_dots(len(flagged), len(sellers)), "dots")

with st.container(key="gap-weekly"), st.container(key="weekly"):
    left, right = st.columns([0.8, 1], gap="large", vertical_alignment="center")
    with left:
        graphics.draw(graphics.jumps(monthly["tasa"], peaks), "jumps")
    with right:
        st.header("Y cada semana, vigilar si algo se tuerce", anchor=False)
        said = " y ".join(f"{number(100 * v, 1)} en {month_name(d, year=False)}" for d, v in rises.items())
        st.html(
            f'<p class="lead">Las dos rachas subieron de golpe, en puntos de un mes al siguiente: {said}. Las '
            "alertas avisan cuando una semana es mucho peor que las 8 anteriores.</p>"
        )
        st.page_link("views/alerts.py", label="Ver las semanas con alerta")

examples = load("examples")
examples = examples[examples["text"].str.len().between(40, 130) & (examples["review_score"] == 1)]
with st.container(key="gap-voices"), st.container(border=True, key="panel-voices"):
    columns = st.columns([0.7, 1, 1], gap="large")
    columns[0].html(
        f'<p class="score">{number(cube["suma_notas"].sum() / total, 2)}</p>'
        f'{star_html(cube["suma_notas"].sum() / total)}'
        f'<p class="soft">Nota media de {number(total)} reseñas. El {percent(share_bad)} son malas.</p>'
    )
    for column, group in zip(columns[1:], [long, short], strict=True):
        row = examples[examples["entrega"] == group].iloc[0]
        column.html(
            f'<div class="quote">{quote(row["text"].split(" | ")[-1])}<p class="soft">{escape(row["summary_es"])}</p>'
            f'{star_html(row["review_score"])}<p class="soft">{row["estado"]}, {month_name(row["semana"])}. '
            f"Llegó {'más de 7' if group == long else 'de 1 a 7'} días tarde.</p></div>"
        )
