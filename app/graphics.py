"""Piezas dibujadas para la página de inicio: HTML y SVG estáticos, sin interacción.

Cada una tiene un texto alternativo. Las gráficas anchas llevan otra versión para el móvil, porque
un SVG encogido deja las letras ilegibles; style.css muestra solo la que corresponde.
"""

from html import escape

import pandas as pd
import streamlit as st

from app.common import (
    INK,
    LATE,
    LINE,
    MONTHS,
    ON_TIME,
    RED,
    SOFT_MARK,
    WHITE,
    month_name,
    number,
    percent,
)

# st.html borra los SVG, y un componente no. El dibujo se inserta sin limpiar: aquí solo pueden
# llegar las piezas de este módulo, hechas con cifras, y nunca texto de clientes.
_drawing = st.components.v2.component(
    "drawing",
    html='<div class="drawing"></div>',
    js="""export default ({ parentElement, data }) => {
        parentElement.querySelector(".drawing").innerHTML = data;
    }""",
    isolate_styles=False,
)


# Un lector de pantalla solo anuncia un cambio si el bloque sigue siendo el mismo, y st.html lo
# reemplaza entero. Aquí tampoco puede llegar texto de clientes.
_status = st.components.v2.component(
    "status",
    html='<div class="status" role="status"></div>',
    js="""export default ({ parentElement, data }) => {
        const status = parentElement.querySelector(".status");
        if (status.innerHTML !== data) status.innerHTML = data;
    }""",
    isolate_styles=False,
)


def draw(svg: str, key: str) -> None:
    _drawing(data=svg, key=key)


def announce(html: str, key: str) -> None:
    """Resultado que cambia al usar un control y que un lector de pantalla debe decir."""
    _status(data=html, key=key)


def _line(points: list[tuple[float, float]]) -> str:
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def _svg(width: float, height: float, label: str, body: str, css: str = "") -> str:
    return (
        f'<svg class="{css}" viewBox="0 0 {width:g} {height:g}" role="img" aria-label="{escape(label)}">{body}</svg>'
    )


def streak(rate: pd.Series, peak: int, normal: float) -> tuple[int, int]:
    """Primera y última posición de una racha: desde el mes anterior hasta que vuelve a lo normal."""
    end = peak
    while end + 1 < len(rate) and rate.iloc[end + 1] <= rate.iloc[end]:
        end += 1
        if rate.iloc[end] < normal:
            break
    return max(peak - 1, 0), end


def month_curve(monthly: pd.DataFrame, peaks: pd.Series, normal: float) -> str:
    """Malas reseñas por mes, a todo el ancho de la banda y con las rachas en rojo."""
    rate = monthly["tasa"]
    positions = sorted(rate.index.get_indexer(peaks.index))
    said = ", ".join(f"{month_name(rate.index[i])} con el {percent(rate.iloc[i])}" for i in positions)
    label = (
        f"Malas reseñas por mes, de {month_name(rate.index[0])} a {month_name(rate.index[-1])}. "
        f"Las rachas llegaron a su máximo en {said}."
    )
    return "".join(
        _svg(width, height, label, _month_body(monthly, positions, normal, width, height, bottom, top, small), css)
        for width, height, bottom, top, small, css in [
            (1300, 470, 44, 110, False, "wide"), (390, 280, 30, 62, True, "narrow"),
        ]
    )


def _month_body(monthly, positions, normal, width, height, bottom, top, small) -> str:
    rate, base = monthly["tasa"], height - bottom
    scale = (base - top) / rate.max()
    points = [(width * i / (len(rate) - 1), base - v * scale) for i, v in enumerate(rate)]
    out = [f'<path d="{_line(points)}L{width} {height}L0 {height}Z" fill="{WHITE}"/>']
    for i in positions:
        a, b = streak(rate, i, normal)
        out.append(f'<path d="{_line(points[a:b + 1])}L{points[b][0]:.1f} {base}L{points[a][0]:.1f} {base}Z" fill="{RED}"/>')
    out.append(
        f'<path d="{_line(points)}" fill="none" stroke="{INK}" stroke-width="{3 if small else 4}" stroke-linejoin="round"/>'
        f'<path d="M0 {base}H{width}" stroke="{INK}" stroke-width="1.5"/>'
    )
    left, gap = (20, 36) if small else (60, 44)
    until = points[streak(rate, positions[0], normal)[0]][0] - 8 if positions else width
    for value in (0.05, 0.10):
        y = base - value * scale
        out.append(
            f'<path d="M{left + gap} {y:.1f}H{until:.1f}" stroke="{LINE}"/>'
            f'<text x="{left}" y="{y + 5:.1f}" class="axis">{percent(value, 0)}</text>'
        )
    # Bajo el eje: los picos y, donde queda sitio, un mes de cada cinco
    room = 60 if small else 110
    shown = list(positions)
    for i in range(1, len(rate) - 1, 5):
        if all(abs(points[i][0] - points[j][0]) >= room for j in shown):
            shown.append(i)
    for i in shown:
        x = min(max(points[i][0], 30), width - 30)
        date = rate.index[i]
        year = f"{date.year % 100}" if small else str(date.year)
        out.append(
            f'<text x="{x:.1f}" y="{base + (20 if small else 28)}" class="axis" text-anchor="middle">'
            f"{MONTHS[date.month - 1]} {year}</text>"
        )
    for order, i in enumerate(positions):
        # La primera racha se rotula a la izquierda y la última a la derecha, para que no choquen
        last = order == len(positions) - 1
        x, y = points[i]
        name = month_name(rate.index[i], year=False)
        if small:
            x, anchor = (x, "middle") if last else (x - 10, "end")
            y -= 10 if last else 6
            out.append(
                f'<text x="{x:.1f}" y="{y - 22:.1f}" class="name" text-anchor="{anchor}">{name.capitalize()}</text>'
                f'<text x="{x:.1f}" y="{y:.1f}" class="peak" text-anchor="{anchor}">{percent(rate.iloc[i])}</text>'
            )
            continue
        x, anchor = (x + 20, "start") if last else (x - 14, "end")
        y = y if last else y - 8
        after = f"En {month_name(rate.index[i + 1], year=False)} bajó al {percent(rate.iloc[i + 1])}"
        out.append(
            f'<text x="{x:.1f}" y="{y - 72:.1f}" class="name" text-anchor="{anchor}">Racha de {name}</text>'
            f'<text x="{x:.1f}" y="{y - 48:.1f}" class="note" text-anchor="{anchor}">{after}</text>'
            f'<text x="{x:.1f}" y="{y:.1f}" class="peak" text-anchor="{anchor}">{percent(rate.iloc[i])}</text>'
        )
    for (x, y), (date, row) in zip(points, monthly.iterrows(), strict=True):
        out.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="16" fill="transparent"><title>{month_name(date)}: '
            f'{percent(row["tasa"])} de malas reseñas ({number(row["reseñas"])} reseñas)</title></circle>'
        )
    return "".join(out)


def delivery_share(rate: pd.DataFrame) -> str:
    """Malas reseñas según cómo llegó el pedido, en barras."""
    names = {LATE[0]: "De 1 a 7 días tarde"}
    return '<ul class="share" role="list">' + "".join(
        f'<li class="{"good" if group == ON_TIME else "bad"}"><span>{names.get(group, group)}</span>'
        f'<div><i style="width:{80 * row["tasa"]:.1f}%"></i><b>{percent(row["tasa"])}</b></div></li>'
        for group, row in rate.iterrows()
    ) + "</ul>"


def seller_dots(flagged: int, total: int) -> str:
    """Un punto por vendedor; los que conviene revisar, primero, más grandes y en rojo."""
    label = f"{total} vendedores, {flagged} marcados para revisar"
    out = ""
    for width, per_row, small in [(1180, 70, False), (350, 25, True)]:
        step, rows = width / per_row, -(-total // per_row)
        dots = []
        for i in range(total):
            row, column = divmod(i, per_row) if small else divmod(i, rows)[::-1]
            color, size = (RED, 0.36) if i < flagged else (SOFT_MARK, 0.22)
            dots.append(
                f'<circle cx="{(column + 0.5) * step:.1f}" cy="{(row + 0.5) * step:.1f}" r="{size * step:.1f}" fill="{color}"/>'
            )
        out += _svg(width, rows * step, label, "".join(dots), "narrow" if small else "wide")
    return out


def jumps(rate: pd.Series, peaks: pd.Series) -> str:
    """Cuánto subió cada racha de un mes al siguiente."""
    base, scale = 230, 176 / rate.max()
    out, said = [f'<path d="M0 {base}H470" stroke="{INK}" stroke-width="1.5"/>'], []
    for x, i in zip((28, 278), sorted(rate.index.get_indexer(peaks.index)), strict=False):
        before, after, end = rate.iloc[i - 1], rate.iloc[i], x + 140
        a, b = base - before * scale, base - after * scale
        said.append(f"del {percent(before)} al {percent(after)} en {month_name(rate.index[i])}")
        out.append(
            f'<path d="M{x} {a:.1f}V{base}M{end} {b:.1f}V{base}" stroke="{LINE}"/>'
            f'<path d="M{x} {a:.1f}L{end} {b:.1f}" stroke="{RED}" stroke-width="4"/>'
            f'<circle cx="{x}" cy="{a:.1f}" r="6" fill="{INK}"/><circle cx="{end}" cy="{b:.1f}" r="8" fill="{RED}"/>'
            f'<text x="{x + 10}" y="{a + 26:.1f}" class="value">{percent(before)}</text>'
            f'<text x="{end}" y="{b - 18:.1f}" class="value" text-anchor="middle">{percent(after)}</text>'
            f'<text x="{x}" y="254" class="axis" text-anchor="middle">{MONTHS[rate.index[i - 1].month - 1]}</text>'
            f'<text x="{end}" y="254" class="axis" text-anchor="middle">{MONTHS[rate.index[i].month - 1]} {rate.index[i].year}</text>'
        )
    return _svg(470, 262, f"Subidas de un mes al siguiente: {' y '.join(said)}.", "".join(out))
