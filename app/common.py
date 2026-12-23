"""Datos, formatos y estilo que comparten las páginas del dashboard."""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import APP_DATA_DIR

# El rojo solo marca lo que va mal. Los motivos de cada color están en DESIGN.md
TEAL, RED, GRAY = "#008A75", "#C2402B", "#9DB0AC"
LEGEND = {"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom"}
SERIES = [TEAL, "#B7791F", "#5B5FC7"]
INK, INK_SOFT, GRID = "#12302F", "#4C6663", "#E3EAE8"
CSS = Path(__file__).with_name("style.css")
ON_TIME = "A tiempo"
LATE = ["1-7 días tarde", "Más de 7 días tarde"]
SEVERITY = {0: "Sin problema", 1: "Leve", 2: "Media", 3: "Grave"}
NO_DELIVERY = "Sin entrega registrada"
DELIVERY_ORDER = [ON_TIME, *LATE, NO_DELIVERY]


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_parquet(APP_DATA_DIR / f"{name}.parquet")


def number(value: float, decimals: int = 0) -> str:
    """Formato en español: 1.234,5"""
    return f"{value:z,.{decimals}f}".translate(str.maketrans(",.", ".,"))  # la z evita "-0,0"


def percent(value: float, decimals: int = 1) -> str:
    return f"{number(100 * value, decimals)} %"


def rates(cube: pd.DataFrame, by: str) -> pd.DataFrame:
    """Reseñas, malas reseñas y su proporción por grupo."""
    out = cube.groupby(by)[["reseñas", "malas"]].sum()
    return out.assign(tasa=out["malas"] / out["reseñas"])


def late_share(cube: pd.DataFrame) -> float:
    """Parte de los pedidos entregados que llegó tarde. Los que no llegaron no cuentan."""
    counts = cube.groupby("entrega")["reseñas"].sum()
    delivered = counts.drop(NO_DELIVERY, errors="ignore").sum()
    return counts.reindex(LATE).sum() / delivered if delivered else float("nan")


def worst_streaks(rate: pd.Series, n: int = 2) -> pd.Series:
    """Los meses más altos de rachas distintas: cada uno supera al anterior y al siguiente."""
    around = pd.concat([rate.shift(1), rate.shift(-1)], axis=1).max(axis=1)
    return rate[rate > around].nlargest(n)


def header(title: str, lead: str) -> None:
    st.title(title, anchor=False)
    st.markdown(lead)


def panel(name: str, stretch: bool = False):
    """Fondo blanco para una gráfica o un bloque. `stretch` iguala la altura con el de al lado."""
    return st.container(border=True, key=f"panel-{name}", height="stretch" if stretch else "content")


def facts(values: list[tuple[str, str, str]], score: float | None = None) -> None:
    """Franja de cifras: nombre, valor y con qué se compara. `score` dibuja estrellas en la primera."""
    with st.container(key="facts"):
        for column, (label, value, note) in zip(st.columns(len(values)), values, strict=True):
            column.metric(label, value)
            with column:
                if score is not None:
                    stars(score)
                    score = None
                st.caption(note)


def stars(score: float) -> None:
    st.html(
        f'<span class="stars" role="img" aria-label="{number(score, 0 if score == int(score) else 2)} '
        f'de 5 estrellas">★★★★★<span aria-hidden="true" style="width:{20 * score:.1f}%">★★★★★</span></span>'
    )


def style(fig: go.Figure, height: int, **layout) -> go.Figure:
    top = 70 if "legend" in layout else 10  # en el móvil la leyenda ocupa varias líneas
    fig.update_layout(
        height=height, margin={"l": 0, "r": 10, "t": top, "b": 0}, separators=",.",
        font={"color": INK, "size": 13, "family": "Archivo, sans-serif"},
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        hoverlabel={"bgcolor": "white", "font": {"color": INK}}, **layout,
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, automargin=True, tickfont={"color": INK_SOFT},
                     ticklabelstandoff=8, title={"font": {"size": 13}})
    fig.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True, tickfont={"color": INK_SOFT},
                     ticklabelstandoff=4, title={"font": {"size": 13}})
    return fig


def show(fig: go.Figure) -> None:
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False})


def bars(
    rate: pd.DataFrame, height: int, horizontal: bool = False, what: str = "de malas reseñas",
    bad: tuple[str, ...] = (),
) -> go.Figure:
    """Barras con el porcentaje (`tasa`). Las de `bad` van en rojo."""
    colors = [RED if name in bad else TEAL for name in rate.index]
    labels = [percent(v, 0) for v in rate["tasa"]]
    counts = [number(v) for v in rate["reseñas"]]
    x, y = (rate["tasa"], rate.index) if horizontal else (rate.index, rate["tasa"])
    name = "%{y}" if horizontal else "%{x}"
    fig = go.Figure(go.Bar(
        x=x, y=y, orientation="h" if horizontal else "v", marker={"color": colors, "cornerradius": 4},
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
