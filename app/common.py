"""Datos, formatos y estilo que comparten las páginas del dashboard."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import APP_DATA_DIR

BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#b8b8b8"
INK, INK_SOFT = "#191919", "#666666"
ON_TIME = "A tiempo"
LATE = ["1-7 días tarde", "Más de 7 días tarde"]
SEVERITY = {0: "Sin problema", 1: "Leve", 2: "Media", 3: "Grave"}
DELIVERY_ORDER = [ON_TIME, *LATE, "Sin entrega registrada"]


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_parquet(APP_DATA_DIR / f"{name}.parquet")


def number(value: float, decimals: int = 0) -> str:
    """Formato en español: 1.234,5"""
    return f"{value:,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def percent(value: float, decimals: int = 1) -> str:
    return f"{number(100 * value, decimals)} %"


def rates(cube: pd.DataFrame, by: str) -> pd.DataFrame:
    """Reseñas, malas reseñas y su proporción por grupo."""
    out = cube.groupby(by)[["reseñas", "malas"]].sum()
    return out.assign(tasa=out["malas"] / out["reseñas"])


def style(fig: go.Figure, height: int, **layout) -> go.Figure:
    fig.update_layout(
        height=height, margin={"l": 0, "r": 10, "t": 10, "b": 0}, separators=",.",
        font={"color": INK, "size": 13}, plot_bgcolor="white", paper_bgcolor="white",
        hoverlabel={"bgcolor": "white", "font": {"color": INK}}, **layout,
    )
    fig.update_xaxes(gridcolor="#ececec", zeroline=False, automargin=True, tickfont={"color": INK_SOFT})
    fig.update_yaxes(gridcolor="#ececec", zeroline=False, automargin=True, tickfont={"color": INK_SOFT})
    return fig


def show(fig: go.Figure) -> None:
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False})


def bars(
    rate: pd.DataFrame, height: int, horizontal: bool = False, what: str = "de malas reseñas"
) -> go.Figure:
    """Barras con el porcentaje (`tasa`) y el número de reseñas al pasar el ratón."""
    labels = [percent(v, 0) for v in rate["tasa"]]
    counts = [number(v) for v in rate["reseñas"]]
    x, y = (rate["tasa"], rate.index) if horizontal else (rate.index, rate["tasa"])
    name = "%{y}" if horizontal else "%{x}"
    fig = go.Figure(go.Bar(
        x=x, y=y, orientation="h" if horizontal else "v", marker={"color": BLUE, "cornerradius": 4},
        text=labels, textposition="outside", cliponaxis=False, customdata=counts,
        hovertemplate=f"<b>{name}</b><br>%{{text}} {what}<br>"
        "%{customdata} reseñas<extra></extra>",
    ))
    style(fig, height, bargap=0.35)
    top = max(rate["tasa"].max() * (1.3 if horizontal else 1.15), 0.01)
    if horizontal:
        fig.update_xaxes(visible=False, range=[0, top])
        fig.update_yaxes(autorange="reversed", showgrid=False)
    else:
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(visible=False, range=[0, top])
    return fig
