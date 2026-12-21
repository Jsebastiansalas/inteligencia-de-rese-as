"""Estilo común de los gráficos estáticos (notebooks y README)."""

import matplotlib.pyplot as plt
from matplotlib.figure import Figure

from src.config import FIGURES_DIR

BLUE = "#257de0"
ORANGE = "#f47230"
GRAY = "#b8b8b8"
INK = "#191919"
INK_SOFT = "#666666"


def set_style() -> None:
    plt.rcParams.update(
        {
            "figure.dpi": 110,
            "figure.facecolor": "white",
            "font.size": 10,
            "text.color": INK,
            "axes.labelcolor": INK_SOFT,
            "axes.edgecolor": "#d0d0d0",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titlelocation": "left",
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.titlepad": 12,
            "axes.axisbelow": True,
            "grid.color": "#ececec",
            "xtick.color": INK_SOFT,
            "ytick.color": INK_SOFT,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
        }
    )


def save(fig: Figure, name: str) -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES_DIR / f"{name}.png", dpi=160, bbox_inches="tight")
