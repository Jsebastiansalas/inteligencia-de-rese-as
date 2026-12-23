"""Oculta datos personales antes de mostrar textos o enviarlos a un LLM externo."""

import re
from collections import Counter
from collections.abc import Iterable

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
DATE = re.compile(
    r"(?<!\d)(?:0?[1-9]|[12]\d|3[01])[/.-](?:0?[1-9]|1[0-2])[/.-](?:20)?\d{2}(?!\d)"
)
# Ocho dígitos o más, juntos o separados por espacios, puntos, guiones, barras o paréntesis:
# teléfonos, CPF y números de pedido, también pegados a una palabra ("cel11987654321").
LONG_NUMBER = re.compile(r"(?<!\d)[(+]?\d(?:[\s().\-/]{0,2}\d){7,}(?!\d)")


def _mask_number(match: re.Match) -> str:
    # "15/08/2018 - 20/08/2018" también tiene muchos dígitos, pero son fechas. Se quitan todas antes
    # de contar: un teléfono como 11.98.7654.3210 empieza de forma parecida.
    value = match.group()
    rest, dates = DATE.subn("", value)
    return value if dates and sum(c.isdigit() for c in rest) < 8 else "[número]"


def mask_personal_data(text: str) -> str:
    """Reemplaza correos y números largos. No detecta nombres de personas."""
    return LONG_NUMBER.sub(_mask_number, EMAIL.sub("[correo]", text))


URL = re.compile(r"https?://|www\.", re.IGNORECASE)
WORD = re.compile(r"[^\W\d_]+")
# Firmas, presentaciones, tratamientos y direcciones: suelen ir junto a un nombre o un dato personal
CUES = re.compile(
    r"\b(?:nome|chamo|att|ats|ass|assinado|atenciosamente|abraços?|sra?|sr[ªº]?|dona|seu|cpf|rg|rua|"
    r"avenida|av|bairro|cep|apto|apartamento|whats\w*|zap|marido|esposa|filh[oa]s?|net[oa]s?)\b",
    re.IGNORECASE,
)


class PersonalDataFilter:
    """Señala los textos que podrían identificar a alguien, para no publicarlos.

    Prefiere descartar de más. Considera posible nombre toda palabra con mayúscula que en el resto
    de las reseñas casi nunca aparece en minúscula; también caen marcas y algunas erratas. No es
    infalible: un nombre escrito en minúscula y sin ninguna señal alrededor puede pasar.
    """

    def __init__(self, texts: Iterable[str], min_lowercase: int = 5):
        self.lowercase: Counter = Counter()
        self.capitalized: Counter = Counter()
        self.min_lowercase = min_lowercase
        for text in texts:
            for word in WORD.findall(text):
                counter = self.lowercase if word.islower() else self.capitalized
                counter[word.lower()] += 1

    def _may_be_name(self, word: str) -> bool:
        common = self.lowercase[word.lower()]
        return common < self.min_lowercase or common < self.capitalized[word.lower()] / 2

    def is_suspicious(self, text: str) -> bool:
        if mask_personal_data(text) != text or CUES.search(text) or URL.search(text):
            return True
        words = [w for w in WORD.findall(text) if len(w) > 2 and w[0].isupper()]
        return any(self._may_be_name(word) for word in words)
