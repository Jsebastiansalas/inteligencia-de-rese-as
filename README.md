# Inteligencia de reseñas: qué arreglar primero en un e-commerce

Un e-commerce recibe decenas de miles de reseñas y nadie las lee de forma sistemática. Este proyecto
las convierte en prioridades: **qué falla, cuánto pesa y por dónde empezar**.

> **Los retrasos de más de 7 días son solo el 2,9 % de los pedidos entregados, pero evitarlos bajaría las
> malas reseñas del 12,7 % al 10,8 %.**

**[Abrir el dashboard](https://inteligencia-de-rese-as-dzvm9mumq789uecpoqbjzn.streamlit.app)** (si lleva tiempo sin visitas, tarda un poco en arrancar)

![Página de resumen del dashboard](reports/figures/06_dashboard_resumen.png)

*Datos: unas 98.000 reseñas reales de Olist, un marketplace brasileño (2016–2018). Mala reseña = 1 o 2
estrellas.*

## Qué debería hacer la empresa

1. **Evitar los retrasos largos.** Un pedido que llega más de 7 días tarde tiene unos **68 puntos
   porcentuales** más de probabilidad de recibir una mala reseña que uno parecido que llega a tiempo.
2. **Revisar a 51 vendedores, no a los 3.078.** Reciben el 13 % de las reseñas, pero el 20 % de las malas.
3. **Vigilar cada semana.** Una alerta simple habría señalado las crisis de diciembre de 2017 y marzo
   de 2018.

![Puntos porcentuales más de malas reseñas según la demora](reports/figures/05_efecto_demora.png)

El efecto casi no cambia al comparar solo pedidos del mismo vendedor. Aun así, son estimaciones con datos
observados, no un experimento.

## De qué se quejan los clientes

Gemini lee cada queja y devuelve sus problemas, la gravedad y un resumen en español.

![Problemas de las quejas y pedidos que no llegaron a tiempo](reports/figures/05_problemas.png)

- **"No recibido" es el problema prioritario**: el 24 % de las quejas. Bajó a la mitad desde principios de
  2018.
- **"Producto equivocado" va en aumento:** de 1,7 a 2,7 quejas por cada 100 reseñas entre finales de 2017 y
  mediados de 2018. Mejorar la logística no lo resuelve: hay que revisar anuncios y preparación de pedidos.
- **Lo que escriben los clientes coincide con los datos de entrega:** el 79 % de los "no recibido" son
  pedidos que no llegaron a tiempo, frente al 6 % de los "producto equivocado".

⚠️ **Resultado orientativo.** Sale de una muestra al azar de 8.350 de las 14.445 quejas, y el modelo no siempre
acierta (ver la sección siguiente).

## Cuánto acierta el modelo

Comparado con 52 reseñas etiquetadas a mano que no se usaron para ajustar el prompt:

| | Línea base | Gemini | La persona consigo misma |
|---|---|---|---|
| Aciertos en sentimiento | 65 % (52–79) | **85 %** (75–94) | 94 % |
| Aciertos con la proporción real de estrellas | ≈ 75 % | ≈ 94 % | – |
| F1 al detectar problemas | no los detecta | **0,54** (0,43–0,64) | 0,60 (0,48–0,72) |

La muestra tiene más quejas de lo normal, a propósito, para tener ejemplos de cada problema. La segunda fila
devuelve a cada grupo de estrellas su peso real; es aproximada, porque depende de solo 10 reseñas positivas.

Entre paréntesis, el intervalo del 95 %. La última columna compara dos rondas de etiquetas de la misma persona,
hechas a ciegas. **Separar los problemas es difícil también para quien etiqueta**, así que el 0,54 se lee frente a
0,60, no frente a 1. Detalle en [04_llm_evaluation](notebooks/04_llm_evaluation.ipynb).

## Cómo funciona

```mermaid
flowchart LR
    A[Pedidos y reseñas<br/>DuckDB] --> B[Limpieza y<br/>datos personales]
    B --> C[Línea base<br/>TF-IDF + regresión logística]
    B --> D[Descubrir temas<br/>BERTopic]
    D --> E[Categorías<br/>de negocio]
    E --> F[Clasificar quejas<br/>Gemini]
    B --> F
    F --> G[Impacto, vendedores<br/>y alertas]
    B --> G
    G --> H[Dashboard<br/>Streamlit]
```

| Paso | Qué se hizo | Detalle |
|---|---|---|
| Exploración | El 79 % de las reseñas de pedidos con más de 7 días de retraso son malas, frente al 9 % de los que llegan a tiempo | [01_eda](notebooks/01_eda.ipynb) |
| Línea base | F1 macro de **0,68** en 8.428 reseñas de prueba; predecir siempre "positivo" da 0,26 | [02_baseline](notebooks/02_baseline.ipynb) |
| Temas | 49 grupos de quejas, resumidos en 7 categorías; de ellas sale la lista de problemas que usa el LLM | [03_topic_discovery](notebooks/03_topic_discovery.ipynb) |
| LLM | Respuestas con formato validado, resultados guardados para no pagar dos veces y prompt con las mismas reglas que el etiquetado manual | [src/classify](src/classify) |
| Evaluación | Comparación con etiquetas manuales, márgenes de error y costo de dos modelos de Gemini | [04_llm_evaluation](notebooks/04_llm_evaluation.ipynb) |
| Negocio | Regresión con controles de categoría, estado, mes, precio y flete | [05_business_insights](notebooks/05_business_insights.ipynb) |

**Costo del LLM:** unos 0,18 USD por cada 1.000 reseñas con `gemini-3.5-flash-lite`, a precios de diciembre
de 2026. Las 14.445 quejas costarían unos 2,60 USD.

## El dashboard

Ocho páginas: resumen con simulador de escenarios, problemas, explorador de reseñas, entregas, vendedores,
alertas, calidad del modelo y una **demo en vivo** que clasifica la reseña que escribas.

![Demo que clasifica una reseña al momento](reports/figures/06_dashboard_demo.png)

**Privacidad.** Los correos y números largos se ocultan antes de enviar un texto a Gemini. El dashboard usa
datos agregados y 268 reseñas elegidas con un filtro que descarta posibles nombres, contactos y direcciones,
y revisadas después una por una.

## Limitaciones y próximos pasos

- **La evaluación del LLM es pequeña.** Son 52 reseñas etiquetadas por una sola persona. El siguiente paso es
  que dos personas etiqueten las mismas y acuerden las diferencias. Las estrellas no bastan como referencia: en las reseñas de 3
  estrellas, el texto suele ser una queja o un elogio claro.
- **Falta clasificar el resto de las quejas.** Los porcentajes por problema pueden cambiar un poco.
- **No prueba causa y efecto.** Los pedidos se compararon con otros parecidos, pero puede haber diferencias
  que los datos no muestran.
- **Las reseñas no representan a todos los clientes:** muchos solo ponen estrellas, sin escribir.

## Datos

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
(unos 100 mil pedidos, 2016–2018). Licencia CC BY-NC-SA 4.0, también para los datos derivados de `app/data`.

## Cómo ejecutarlo

Requisito: [uv](https://docs.astral.sh/uv/) (instala Python automáticamente).

Para ver solo el dashboard no hace falta descargar los datos:

```powershell
uv run --extra app --extra llm streamlit run app/dashboard.py
```

La demo en vivo necesita además una clave gratuita de Gemini en `.env` (ver `.env.example`).

Para repetir todo el análisis:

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

# 9. Clasificar las quejas, preparar los datos del dashboard y abrirlo
uv run --extra llm python -m src.classify.llm_classifier --data complaints
uv run --all-extras python -m src.insights.export
uv run --extra app --extra llm streamlit run app/dashboard.py

# 10. Correr los tests
uv run --all-extras pytest
```

## Estructura

```
data/        raw (CSV originales), interim, processed, labeled (etiquetas manuales)
notebooks/   análisis paso a paso (01_eda, 02_baseline, ...)
src/         código reutilizable: carga, clasificación, evaluación, insights
app/         dashboard en Streamlit, con datos agregados y 268 reseñas sin señales de datos personales
tools/       herramienta para etiquetar reseñas a mano
reports/     gráficos y capturas para este README
DESIGN.md    colores, letra y criterios visuales del dashboard
docs/        guion del video y texto para LinkedIn
tests/       pruebas automáticas
```
