import pandas as pd
import streamlit as st

from app.common import header, load, number, percent
from src.classify.taxonomy import TAXONOMY

GOAL = 100  # etiquetas de la evaluación final
STARS = {"negativo": "1 o 2 estrellas", "neutro": "3 estrellas", "positivo": "4 o 5 estrellas"}

quality = load("quality")
manual = quality[quality["seccion"] == "manual"].set_index("modelo")
weighted = quality[quality["seccion"] == "manual_ponderado"].set_index("modelo")["valor"]
labels = int(quality.loc[quality["seccion"] == "avance", "valor"].iloc[0])
cost = quality.loc[quality["seccion"] == "costo", "valor"].iloc[0]

header(
    "Cuánto acierta Gemini",
    "Cuánto se puede confiar en su clasificación, comparada con un modelo clásico "
    "(TF-IDF + regresión logística)."
)

if manual.empty:
    st.warning(
        f"**La evaluación final está pendiente:** hay {labels} de {GOAL} reseñas etiquetadas a mano. "
        "Hasta completarla, la clasificación de problemas es preliminar.",
        icon=":material/pending:",
    )
else:
    st.subheader("Frente a las etiquetas hechas a mano", anchor=False)
    with st.container(key="facts"):
        columns = st.columns(len(manual) + 1)
    for column, (model, row) in zip(columns, manual.iterrows(), strict=False):
        column.metric(f"Sentimiento, {model}", percent(row["valor"], 0))
        column.caption(f"entre {percent(row['bajo'], 0)} y {percent(row['alto'], 0)}")
    problems = quality[quality["seccion"].str.startswith("problema:")].pivot(
        index="medida", columns="seccion", values="valor"
    )
    counts = quality[quality["seccion"] == "problema:f1"].set_index("medida")["n"]
    columns[-1].metric(
        "Problemas, Gemini (F1)", number(problems.loc["global (micro)", "problema:f1"], 2)
    )
    overall = quality[(quality["seccion"] == "problema:f1") & (quality["medida"] == "global (micro)")].iloc[0]
    columns[-1].caption(f"entre {number(overall['bajo'], 2)} y {number(overall['alto'], 2)}")
    st.caption(
        f"Sobre {int(manual['n'].iloc[0])} reseñas. **Sentimiento:** en cuántas coincide con la etiqueta. "
        "**F1:** 0 es lo peor y 1 es perfecto. El rango tiene en cuenta que son pocas. La línea base no "
        "detecta problemas."
    )
    st.info(
        "**Estas reseñas tienen más quejas de lo normal, a propósito,** para tener ejemplos de cada problema. "
        f"Con la proporción real de estrellas, el acierto en sentimiento sería de cerca del "
        f"{percent(weighted['Gemini'], 0)} con Gemini y del {percent(weighted['Línea base'], 0)} con la línea "
        "base. Es una cifra aproximada: depende de unas pocas reseñas positivas.",
        icon=":material/balance:",
    )
    st.dataframe(
        pd.DataFrame({
            "Problema": [name for name, _ in TAXONOMY.values()],
            "Reseñas": [int(counts[key]) for key in TAXONOMY],
            "Acierta": [percent(problems.loc[k, "problema:precision"], 0) for k in TAXONOMY],
            "Detecta": [
                percent(problems.loc[k, "problema:recall"], 0) if counts[k] else "sin casos" for k in TAXONOMY
            ],
        }),
        hide_index=True,
    )
    st.caption(
        "**Acierta:** de las veces que marca el problema, en cuántas coincide con la etiqueta. **Detecta:** "
        "de las reseñas que lo tienen, cuántas encuentra. Con pocas reseñas de un problema, su porcentaje es "
        "solo orientativo."
    )
    person = quality[quality["seccion"] == "consistencia"].set_index("medida")
    if not person.empty:
        f1 = person.loc["problemas_f1"]
        st.info(
            f"**Clasificar los problemas también es difícil para una persona.** La misma persona etiquetó "
            f"{int(f1['n'])} reseñas dos veces, sin ver sus respuestas anteriores, y solo coincidió consigo "
            f"misma con un F1 de {number(f1['valor'], 2)}. El resultado de Gemini se debe leer frente a esa "
            f"cifra, no frente a 1. En sentimiento, repitió la respuesta en el "
            f"{percent(person.loc['sentimiento', 'valor'], 0)}.",
            icon=":material/group:",
        )

st.subheader("Frente a las estrellas", anchor=False)
stars = quality[quality["seccion"] == "estrellas"]
shares = stars.pivot(index="medida", columns="modelo", values="valor").loc[list(STARS)]
counts = stars.groupby("medida")["n"].first()
st.markdown("Con qué frecuencia el sentimiento del texto coincide con las estrellas del cliente.")
st.dataframe(
    pd.DataFrame({
        "Reseñas de": list(STARS.values()),
        "Cantidad": [int(counts[key]) for key in STARS],
        **{model: [percent(v, 0) for v in shares[model]] for model in ("Línea base", "Gemini")},
    }),
    hide_index=True,
)
st.info(
    "**Las estrellas no son la respuesta correcta.** La línea base aprendió de ellas y Gemini solo lee el "
    "texto. En las de 3 estrellas, muchos clientes cuentan una queja o un elogio claro, y Gemini no las "
    "marca como neutras. Por eso la evaluación final usa etiquetas hechas a mano.",
    icon=":material/info:",
)

st.subheader("Costo", anchor=False)
with st.container(key="facts-cost"):
    st.metric("Por cada 1.000 reseñas", f"{number(cost, 2)} USD")
st.caption("Equivalente en el nivel de pago de Gemini. La línea base no tiene costo por reseña.")
