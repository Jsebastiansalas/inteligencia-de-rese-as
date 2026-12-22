import plotly.graph_objects as go
import streamlit as st

from app.common import BLUE, GRAY, LATE, ORANGE, load, show, style
from src.insights.alerts import MIN_REVIEWS, detect_spikes

cube = load("cube")
st.markdown("Avisa cuando una semana es mucho peor que las 8 anteriores.")

a, b, c = st.columns(3)
measure = a.segmented_control(
    "Qué vigilar", ["Malas reseñas", "Entregas tarde"], default="Malas reseñas", required=True
)
states = b.multiselect("Estado del cliente", sorted(cube["estado"].unique()), placeholder="Todos")
threshold = c.slider("Sensibilidad (desviaciones)", 2.0, 5.0, 3.0, 0.5, help="Más bajo, más alertas")

if states:
    cube = cube[cube["estado"].isin(states)]
if measure == "Malas reseñas":
    cases = cube["malas"]
else:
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
fig.add_scatter(x=shown.index, y=shown["esperada"], name="Lo normal", line={"color": GRAY, "width": 2},
                hovertemplate="%{y:.1%}")
fig.add_scatter(x=shown.index, y=shown["tasa"], name=measure, line={"color": BLUE, "width": 2},
                hovertemplate="%{y:.1%}")
fig.add_scatter(x=alerts.index, y=alerts["tasa"], name="Alerta", mode="markers", hoverinfo="skip",
                marker={"color": ORANGE, "size": 11, "line": {"color": "white", "width": 2}})
style(fig, 400, hovermode="x unified", legend={"orientation": "h", "y": 1.1, "x": 0})
fig.update_xaxes(showgrid=False, tickformat="%m/%Y", hoverformat="Semana del %d/%m/%Y")
fig.update_yaxes(tickformat=".0%", rangemode="tozero")
show(fig)

st.subheader(f"{len(alerts)} semanas con alerta")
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
