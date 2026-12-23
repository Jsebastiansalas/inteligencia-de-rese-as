import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.common import (
    INK,
    LATE,
    LEGEND,
    NO_DELIVERY,
    RED,
    SOFT_MARK,
    header,
    load,
    panel,
    percent,
    show,
    style,
)
from src.insights.alerts import MIN_REVIEWS, detect_spikes

cube = load("cube")
header("Semanas que se salieron de lo normal", "Avisa cuando una semana es mucho peor que las 8 anteriores.")

a, b, c = st.columns(3)
measure = a.segmented_control(
    "Qué vigilar", ["Malas reseñas", "Entregas tarde"], default="Malas reseñas", required=True
)
states = b.multiselect("Estado del cliente", sorted(cube["estado"].unique()), placeholder="Todos")
threshold = c.slider("Sensibilidad (desviaciones)", 2.0, 5.0, 3.0, 0.5, format="%.1f", help="Más bajo, más alertas")

if states:
    cube = cube[cube["estado"].isin(states)]
if measure == "Malas reseñas":
    cases = cube["malas"]
else:
    cube = cube[cube["entrega"] != NO_DELIVERY]
    cases = cube["reseñas"].where(cube["entrega"].isin(LATE), 0)

weekly = cube.assign(casos=cases).groupby("semana").agg(casos=("casos", "sum"), total=("reseñas", "sum"))
weekly = weekly.asfreq("7D", fill_value=0)
weekly["tasa"] = weekly["casos"] / weekly["total"].where(weekly["total"] > 0)
weekly = detect_spikes(weekly, threshold=threshold)
shown = weekly[weekly["total"] >= MIN_REVIEWS]
if shown.empty:
    st.info(f"Ninguna semana llega a {MIN_REVIEWS} reseñas. Elige más estados.")
    st.stop()
alerts = shown[shown["alerta"]]

fig = go.Figure()
fig.add_scatter(x=shown.index, y=shown["esperada"], name="Lo normal", line={"color": SOFT_MARK, "width": 2, "dash": "dash"},
                hovertemplate="%{y:.1%}")
fig.add_scatter(x=shown.index, y=shown["tasa"], name=measure, line={"color": INK, "width": 2.5},
                hovertemplate="%{y:.1%}")
fig.add_scatter(x=alerts.index, y=alerts["tasa"], name="Alerta", mode="markers", hoverinfo="skip",
                marker={"color": RED, "size": 13, "symbol": "diamond", "line": {"color": "white", "width": 2}})
style(fig, 420, hovermode="x unified", legend=LEGEND)
fig.update_xaxes(showgrid=False, tickformat="%m/%Y", hoverformat="Semana del %d/%m/%Y")
fig.update_yaxes(tickformat=".0%", rangemode="tozero")
with panel("weeks"):
    st.header(f"{measure} por semana", anchor=False)
    show(fig, pd.DataFrame({
        "Semana del": shown.index.strftime("%d/%m/%Y"), measure: [percent(v) for v in shown["tasa"]],
        "Lo normal": ["sin datos" if pd.isna(v) else percent(v) for v in shown["esperada"]],
        "Alerta": ["sí" if v else "no" for v in shown["alerta"]],
    }).set_index("Semana del"))

st.header("1 semana con alerta" if len(alerts) == 1 else f"{len(alerts)} semanas con alerta", anchor=False)
if len(alerts):
    table = alerts[["casos", "total", "tasa", "esperada", "z"]].reset_index()
    table[["tasa", "esperada"]] *= 100
    st.dataframe(table.iloc[::-1], hide_index=True, column_config={
        "semana": st.column_config.DateColumn("Semana del", format="DD/MM/YYYY"),
        "casos": measure, "total": "Reseñas",
        "tasa": st.column_config.NumberColumn("%", format="%.1f %%"),
        "esperada": st.column_config.NumberColumn("% normal", format="%.1f %%"),
        "z": st.column_config.NumberColumn("Desviaciones", format="%.1f"),
    })
st.caption(
    f"Solo semanas con {MIN_REVIEWS} reseñas o más. Después de una crisis larga, la referencia queda "
    "alta unas semanas y puede ocultar otra subida."
)
