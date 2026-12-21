"""Categorías de negocio de las quejas. Las usan el análisis de temas y el prompt del LLM."""

import pandas as pd

from src.config import TOPIC_MAPPING_PATH

# clave -> (nombre visible, definición)
TAXONOMY = {
    "no_recibido": ("No recibido", "El cliente dice que el pedido completo no ha llegado."),
    "demora": ("Demora", "El pedido llegó, pero tarde, o el plazo de entrega es muy largo."),
    "incompleto": ("Pedido incompleto", "Llegó solo una parte: faltan unidades, piezas o accesorios."),
    "equivocado": (
        "Producto equivocado",
        "Llegó otro producto, color o modelo, o no coincide con el anuncio (incluye falsificados).",
    ),
    "defectuoso": ("Defectuoso o dañado", "Llegó roto, dañado o no funciona."),
    "calidad": ("Mala calidad", "Es el producto pedido y funciona, pero decepciona: material, acabado."),
    "atencion": (
        "Atención y reembolsos",
        "Problemas con la tienda: falta de respuesta, cancelaciones, devoluciones o reembolsos.",
    ),
    "otro": ("Otro", "Un problema que no encaja en las demás, como la falta de factura."),
}

# Etiquetas que solo existen al agrupar temas; el LLM no las usa.
MIXED = "mixto"  # el grupo junta problemas distintos (p. ej. todas las quejas sobre relojes)
NO_COMPLAINT = "sin_queja"  # elogios o textos sin problema
UNCLUSTERED = "sin_grupo"  # tema -1


def attach_categories(topics: pd.DataFrame, summary: pd.DataFrame) -> pd.Series:
    """Asigna a cada reseña la categoría de su tema, según la asignación hecha a mano.

    La numeración de los temas puede cambiar con otras versiones de las librerías.
    Por eso se comprueba que las palabras clave sigan siendo las que se revisaron.
    """
    mapping = pd.read_csv(TOPIC_MAPPING_PATH, index_col="topic")
    current = summary.loc[summary.index >= 0, "palabras"].sort_index()
    if not mapping["palabras"].sort_index().equals(current):
        raise ValueError(
            f"Los temas cambiaron respecto a {TOPIC_MAPPING_PATH.name}. "
            "Revisa los temas nuevos y actualiza la asignación."
        )
    return topics["topic"].map(mapping["categoria"]).fillna(UNCLUSTERED)
