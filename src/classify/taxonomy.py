"""Categorías de negocio de las quejas. Las usan el análisis de temas y el prompt del LLM."""

import pandas as pd

from src.config import TOPIC_MAPPING_PATH

# clave -> (nombre visible, definición con un ejemplo inventado)
TAXONOMY = {
    "no_recibido": (
        "No recibido",
        'No ha llegado nada del pedido. Ej.: "Pasó un mes y no llega nada".',
    ),
    "demora": (
        "Demora",
        ("El pedido sí llegó, pero tarde o tras una espera larga, o se critica el plazo de entrega. "
        'Ej.: "Llegó bien, pero tardó mucho".'),
    ),
    "incompleto": (
        "Pedido incompleto",
        ("Llegó una parte y faltan unidades, piezas o accesorios. "
        'Ej.: "Pedí 3 tazas y llegaron 2".'),
    ),
    "equivocado": (
        "Producto equivocado",
        ("Llegó otro producto, color, talla o modelo, o es distinto del anuncio, incompatible con lo "
        'anunciado o falsificado. Ej.: "Pedí una lámpara y llegó un florero".'),
    ),
    "defectuoso": (
        "Defectuoso o dañado",
        ("El producto o su embalaje llegó roto o dañado, o el producto no funciona. "
        'Ej.: "La licuadora no enciende".'),
    ),
    "calidad": (
        "Mala calidad",
        ("Es el producto pedido y funciona, pero decepciona por su material, acabado, tamaño o "
        'rendimiento. Ej.: "Me gusta, aunque la tela es fina".'),
    ),
    "atencion": (
        "Atención y reembolsos",
        ("La tienda no responde, cancela, no tiene stock o no resuelve un cambio, devolución o "
        'reembolso. Ej.: "Escribí tres veces y nadie contesta".'),
    ),
    "otro": (
        "Otro",
        ('Un problema que no encaja en las demás, como el costo del envío o la factura. '
        'Ej.: "El envío es carísimo".'),
    ),
}

# Reglas comunes para quien etiqueta a mano y para el LLM: ambos deben usar el mismo criterio.
SENTIMENT_RULES = {
    "negativo": "predomina la queja, o solo cuenta un problema, aunque lo diga con calma.",
    "neutro": "lo bueno y lo malo se equilibran, o no opina ni cuenta un problema.",
    "positivo": "predomina la satisfacción, aunque mencione algún detalle malo.",
}
TOPIC_RULES = [
    "Marca todos los problemas que mencione, aunque sean leves o el tono sea positivo.",
    "Si no menciona ninguno, no marques nada.",
    'Si no llegó nada, es "No recibido" y no "Demora", aunque el plazo haya vencido.',
    'Si llegó solo una parte, es "Pedido incompleto" y no "No recibido".',
    'Si llegó algo distinto de lo pedido, es "Producto equivocado" y no "Pedido incompleto".',
    'Pedir un cambio o reembolso no basta para "Atención": la tienda tiene que haber fallado.',
]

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
