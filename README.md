# Inteligencia de reseñas de clientes con NLP y LLMs

> 🚧 Proyecto en construcción. El plan completo está en [PLAN.md](PLAN.md).

## Problema

Un e-commerce recibe decenas de miles de reseñas y nadie las lee de forma sistemática.
Operaciones no sabe **qué problema arreglar primero** ni **cuánto le cuesta** cada uno.

Este proyecto clasifica cada reseña por tema y sentimiento con un LLM, detecta tendencias
y conecta las quejas con datos operativos (retrasos, vendedores, categorías) para
**priorizar acciones con impacto medible**.

## Primeros resultados

**El 79 % de las reseñas de pedidos que llegan más de 7 días tarde son negativas, frente al 9 %
de los que llegan a tiempo.**

![Porcentaje de reseñas negativas según los días de retraso](reports/figures/01_retraso_vs_negativas.png)

- Los pedidos tardíos son el 6,5 % de las reseñas, pero el 28 % de las negativas.
- Tres de cada cuatro reseñas de pedidos tardíos se escriben **antes** de recibir el paquete.
- El 57 % de las reseñas negativas son de pedidos que llegaron a tiempo. Descubrir qué falló ahí
  es el objetivo del análisis de texto.

Son asociaciones, no efectos causales. El detalle está en
[01_eda.ipynb](notebooks/01_eda.ipynb).

### Línea base de sentimiento

Un modelo clásico (TF-IDF + regresión logística) que predice el sentimiento a partir del texto,
con las estrellas como etiqueta. Es la referencia que el LLM tendrá que superar.

| Clase | Precisión | Recall | F1 |
|---|---|---|---|
| Negativo | 0,79 | 0,83 | 0,81 |
| Neutro | 0,26 | 0,45 | 0,33 |
| Positivo | 0,96 | 0,85 | 0,90 |
| **Promedio macro** | 0,67 | 0,71 | **0,68** |

Medido en 8.428 reseñas de prueba. Predecir siempre "positivo" da un F1 macro de 0,26. Parte del
error viene de la etiqueta: hay reseñas de 1 estrella que dicen "ótimo". El detalle está en
[02_baseline.ipynb](notebooks/02_baseline.ipynb).

### Temas de las quejas

BERTopic agrupó 14.445 reseñas de 1 a 3 estrellas en 49 grupos, resumidos a mano en 7 categorías.

![Categorías de quejas y porcentaje de pedidos que no llegaron a tiempo](reports/figures/03_categorias.png)

- Los grupos se formaron solo con el texto y aun así coinciden con los datos de entrega: el 70 % de
  "no recibido" son pedidos que no llegaron a tiempo, frente a cerca del 6 % en "defectuoso".
- 617 reseñas de "no recibido" son de pedidos que **el sistema da por entregados**.
- Los conteos son orientativos: más de la mitad de las quejas quedó sin una categoría clara. El LLM
  clasificará cada reseña por separado.

El detalle está en [03_topic_discovery.ipynb](notebooks/03_topic_discovery.ipynb).

### Qué debería hacer la empresa

![Puntos porcentuales más de malas reseñas según la demora](reports/figures/05_efecto_demora.png)

- Un pedido con **más de 7 días de retraso** tiene unos **68 puntos porcentuales** más de probabilidad de
  recibir una mala reseña que uno parecido que llegó a tiempo. Al comparar solo pedidos del mismo
  vendedor, el resultado casi no cambia.
- Son el 2,9 % de los pedidos entregados. Si hubieran llegado a tiempo, las malas reseñas bajarían
  del **12,7 % al 10,8 %**.
- **51 de 3.078 vendedores** reciben el 13 % de las reseñas, pero el 20 % de las malas.
- Una **alerta semanal** simple habría señalado las crisis de diciembre de 2017 y marzo de 2018.

Son estimaciones con datos observados, no un experimento. El detalle está en
[05_business_insights.ipynb](notebooks/05_business_insights.ipynb).

## Datos

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
(unos 100 mil pedidos, 2016–2018). Licencia CC BY-NC-SA 4.0.

## Cómo ejecutarlo

Requisitos: [uv](https://docs.astral.sh/uv/) (instala Python automáticamente).

```powershell
# 1. Instalar dependencias
uv sync

# 2. Descargar el dataset de Kaggle y descomprimir los CSV en data/raw/

# 3. Cargar los datos a DuckDB
uv run python -m src.data.load

# 4. Limpiar las reseñas
uv run python -m src.data.clean

# 5. Entrenar y evaluar la línea base
uv run python -m src.classify.baseline

# 6. Descubrir los temas de las quejas (descarga un modelo de unos 500 MB la primera vez)
uv run --extra nlp python -m src.classify.topics

# 7. Etiquetar a mano las reseñas de prueba (abre una página en el navegador)
uv run --extra app streamlit run tools/labeling.py

# 8. Clasificar con Gemini (necesita GEMINI_API_KEY en .env) y comparar con tus etiquetas
uv run --extra llm python -m src.classify.llm_classifier --data gold --model flash-lite
uv run --extra llm python -m src.classify.llm_classifier --data gold --model flash
uv run --extra llm python -m src.evaluate.compare

# 9. Preparar los datos del dashboard y abrirlo
uv run --extra app python -m src.insights.export
uv run --extra app streamlit run app/dashboard.py

# 10. Correr los tests
uv run --all-extras pytest
```

## Estructura

```
data/        raw (CSV originales), interim, processed, labeled (etiquetas manuales)
notebooks/   análisis paso a paso (01_eda, 02_baseline, ...)
src/         código reutilizable: carga, clasificación, evaluación, insights
app/         dashboard en Streamlit, con los datos agregados que necesita
tools/       herramienta para etiquetar reseñas a mano
reports/     gráficos para este README
tests/       pruebas automáticas
```
