"""Oculta datos personales antes de mostrar textos o enviarlos a un LLM externo."""

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
DATE = re.compile(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}")
# Ocho dígitos o más, juntos o separados por espacios, puntos, guiones, barras o paréntesis:
# teléfonos, CPF y números de pedido.
LONG_NUMBER = re.compile(r"(?<!\w)[(+]?\d(?:[\s().\-/]{0,2}\d){7,}(?!\w)")


def _mask_number(match: re.Match) -> str:
    # "15/08/2018 a 20/08/2018" también tiene muchos dígitos, pero son fechas.
    value = match.group()
    return value if DATE.match(value) else "[número]"


def mask_personal_data(text: str) -> str:
    """Reemplaza correos y números largos. No detecta nombres de personas."""
    return LONG_NUMBER.sub(_mask_number, EMAIL.sub("[correo]", text))
