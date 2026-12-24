"""Datos, formatos y estilo que comparten las páginas del dashboard."""

from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import APP_DATA_DIR

# El rojo solo marca lo que va mal. Los motivos de cada color están en DESIGN.md
INK, RED, WHITE = "#12302B", "#B3121D", "#FFFFFF"
INK_SOFT, LINE, SOFT_MARK = "#4E6661", "#CBD6D3", "#7A938D"
# Las líneas se distinguen también por el trazo y el marcador, no solo por el color
SERIES = [(INK, "solid", "circle"), ("#CF6148", "dash", "diamond"), (SOFT_MARK, "dot", "square")]
LEGEND = {"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom"}
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
LONG_MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
               "octubre", "noviembre", "diciembre"]
CSS = Path(__file__).with_name("style.css")
SCRIPT = Path(__file__).with_name("page.js")
ON_TIME = "A tiempo"
LATE = ["1-7 días tarde", "Más de 7 días tarde"]
SEVERITY = {0: "Sin problema", 1: "Leve", 2: "Media", 3: "Grave"}
NO_DELIVERY = "Sin entrega registrada"
DELIVERY_ORDER = [ON_TIME, *LATE, NO_DELIVERY]


@st.cache_data
def _read(path: Path, modified: int) -> pd.DataFrame:
    return pd.read_parquet(path)


def load(name: str) -> pd.DataFrame:
    """Lee los datos una vez y los vuelve a leer si el archivo cambia, sin reiniciar la web."""
    path = APP_DATA_DIR / f"{name}.parquet"
    return _read(path, path.stat().st_mtime_ns)


def number(value: float, decimals: int = 0) -> str:
    """Formato en español: 1.234,5"""
    return f"{value:z,.{decimals}f}".translate(str.maketrans(",.", ".,"))  # la z evita "-0,0"


def month_name(date: pd.Timestamp, year: bool = True) -> str:
    return LONG_MONTHS[date.month - 1] + (f" de {date.year}" if year else "")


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


def header(title: str, lead: str, home: bool = False):
    """Banda de color con la conclusión de la página. Devuelve la banda, para añadir algo dentro."""
    band = st.container(key="band-home" if home else "band")
    with band:
        st.title(title, anchor=False)
        st.markdown(lead)
    return band


def panel(name: str, stretch: bool = False):
    """Bloque de datos. `stretch` iguala la altura con el de al lado."""
    return st.container(border=True, key=f"panel-{name}", height="stretch" if stretch else "content")


def facts(values: list[tuple[str, str, str]]) -> None:
    """Franja de cifras: nombre, valor y con qué se compara. La primera es la más importante."""
    with st.container(key="facts"):
        for column, (label, value, note) in zip(st.columns(len(values)), values, strict=True):
            column.metric(label, value)
            column.caption(note)


def star_html(score: float) -> str:
    return (
        f'<span class="stars" role="img" aria-label="{number(score, 0 if score == int(score) else 2)} '
        f'de 5 estrellas">★★★★★<span aria-hidden="true" style="width:{20 * score:.1f}%">★★★★★</span></span>'
    )


def quote(text: str) -> str:
    """Texto de un cliente, escapado y con su idioma para los lectores de pantalla."""
    return f'<blockquote lang="pt">{escape(text)}</blockquote>'


def style(fig: go.Figure, height: int, **layout) -> go.Figure:
    top = 70 if "legend" in layout else 10  # en el móvil la leyenda ocupa varias líneas
    fig.update_layout(
        height=height, margin={"l": 0, "r": 10, "t": top, "b": 0}, separators=",.", dragmode=False,
        font={"color": INK, "size": 13, "family": "Schibsted Grotesk, Arial, sans-serif"},
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        hoverlabel={"bgcolor": "white", "font": {"color": INK}}, **layout,
    )
    fig.update_xaxes(gridcolor=LINE, zeroline=False, fixedrange=True, automargin=True, tickfont={"color": INK_SOFT},
                     ticklabelstandoff=8, title={"font": {"size": 13}})
    fig.update_yaxes(gridcolor=LINE, zeroline=False, fixedrange=True, automargin=True, tickfont={"color": INK_SOFT},
                     ticklabelstandoff=4, title={"font": {"size": 13}})
    return fig


def show(fig: go.Figure, data: pd.DataFrame | None = None) -> None:
    """Gráfica y, con `data`, sus cifras en una tabla: sin ratón no se ven los avisos."""
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False})
    if data is not None:
        with st.expander("Ver los datos en una tabla"):
            st.table(data)


def rate_table(rate: pd.DataFrame, name: str, what: str = "Malas reseñas") -> pd.DataFrame:
    """Las cifras de una gráfica de barras, con formato para leerlas."""
    return pd.DataFrame({
        what: [percent(v) for v in rate["tasa"]], "Reseñas": [number(v) for v in rate["reseñas"]],
    }, index=pd.Index(rate.index, name=name))


def bars(
    rate: pd.DataFrame, height: int, horizontal: bool = False, what: str = "de malas reseñas",
    bad: tuple[str, ...] = (),
) -> go.Figure:
    """Barras con el porcentaje (`tasa`). Las de `bad` van en rojo."""
    colors = [RED if name in bad else INK for name in rate.index]
    labels = [percent(v, 0) for v in rate["tasa"]]
    counts = [number(v) for v in rate["reseñas"]]
    x, y = (rate["tasa"], rate.index) if horizontal else (rate.index, rate["tasa"])
    name = "%{y}" if horizontal else "%{x}"
    fig = go.Figure(go.Bar(
        x=x, y=y, orientation="h" if horizontal else "v", marker={"color": colors, "cornerradius": 2},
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
