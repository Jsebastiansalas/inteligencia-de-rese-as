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

# 5. Correr los tests
uv run pytest
```

## Estructura

```
data/        raw (CSV originales), interim, processed, labeled (etiquetas manuales)
notebooks/   análisis paso a paso (01_eda, 02_baseline, ...)
src/         código reutilizable: carga, clasificación, evaluación, insights
app/         dashboard en Streamlit
reports/     gráficos para este README
tests/       pruebas automáticas
```
