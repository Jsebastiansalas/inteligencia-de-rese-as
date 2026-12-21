# Plan del proyecto: Inteligencia de reseñas de clientes con NLP y LLMs

## 1. Problema de negocio (lo primero que lee el reclutador)

> Un e-commerce recibe decenas de miles de reseñas y nadie las lee de forma sistemática.
> El área de operaciones no sabe **qué problema arreglar primero** ni **cuánto le cuesta** cada uno.

**Objetivo:** construir un sistema que clasifique cada reseña por **tema** y **sentimiento**, detecte **tendencias y alertas**, y conecte las quejas con datos operativos (retrasos de entrega, vendedor, categoría) para **priorizar acciones con impacto medible**.

**Pregunta central que responde el proyecto:**
*"¿Cuáles son los 3 problemas que más dañan la satisfacción del cliente, dónde ocurren y qué ganaríamos si los arregláramos?"*

---

## 2. Dataset

**Brazilian E-Commerce Public Dataset by Olist** (Kaggle): unos 100 mil pedidos y unas 40 mil reseñas con texto.

Por qué este y no uno de reseñas sueltas:
- Trae **reseñas + pedidos + fechas de entrega + vendedores + productos** relacionados entre sí. Eso permite validar hipótesis ("¿los retrasos generan quejas?"), algo que un dataset de solo texto no permite.
- Tiene la **nota de 1 a 5 estrellas**, que sirve como etiqueta débil para el sentimiento.
- Las reseñas están en **portugués**. Los LLM y los embeddings multilingües lo manejan sin problema y el dashboard se presenta en español. Eso suma a tu favor: muestra que sabes trabajar con NLP multilingüe.

Tablas clave: `orders`, `order_reviews`, `order_items`, `products`, `sellers`, `customers`.

---

## 3. Etapas

### Etapa 0: Configuración (1–2 días)
- Repositorio en GitHub, entorno con `uv` o `venv`, `requirements.txt` o `pyproject.toml`.
- Descargar los datos y cargarlos en **DuckDB** (consultas SQL rápidas sobre los CSV).
- Escribir el README con el problema de negocio (se puede ir completando).

### Etapa 1: Exploración y limpieza (3–4 días)
- ¿Cuántas reseñas tienen texto? Distribución de estrellas y longitud de los textos.
- Limpieza: nulos, duplicados, emojis, normalización.
- **Primer hallazgo operativo:** cruzar estrellas con días de retraso en la entrega. Es un gráfico muy potente para el README.
- Notebook: `01_eda.ipynb`

### Etapa 2: Línea base clásica (2–3 días)
- **Sentimiento:** TF-IDF + Regresión Logística, usando las estrellas como etiqueta (1–2 = negativo, 3 = neutro, 4–5 = positivo).
- Sirve como punto de comparación: "el LLM mejora X puntos sobre el modelo clásico".
- Notebook: `02_baseline.ipynb`

### Etapa 3: Descubrir los temas (3–4 días)
- Embeddings multilingües (`sentence-transformers`, por ejemplo `paraphrase-multilingual-MiniLM-L12-v2`).
- **BERTopic** para descubrir temas sin etiquetas: entrega, producto defectuoso, producto distinto al anunciado, atención, empaque, etc.
- Con los temas encontrados, definir una **taxonomía final** de 6–8 categorías de negocio.
- Notebook: `03_topic_discovery.ipynb`

### Etapa 4: Clasificación con LLM (4–5 días): el corazón del proyecto
- Prompt con la taxonomía, que devuelva **JSON estructurado**:
  ```json
  {"sentimiento": "negativo", "temas": ["entrega", "empaque"], "severidad": 4, "resumen_es": "Llegó 10 días tarde y la caja venía rota"}
  ```
- Modelo: **Gemini** (Flash-Lite y Flash) en su nivel gratuito, con unas 20 reseñas por petición. Se comparan ambos con la línea base en calidad, costo y velocidad.
- Antes de enviar los textos se ocultan teléfonos, correos y números largos: Google puede usar lo enviado en el nivel gratuito para mejorar sus productos.
- El código permite cambiar de proveedor desde la configuración.
- **Evaluación rigurosa (esto te diferencia):**
  - Etiquetar tú a mano unas **300 reseñas** como conjunto de prueba.
  - Medir precisión, recall y F1 por tema, comparar con la línea base y mostrar la matriz de confusión.
  - Analizar los errores: ¿en qué se equivoca el LLM?
- Guardar los resultados en caché (no volver a pagar por las mismas reseñas) y documentar el **costo total** del procesamiento.
- Código: `src/classify/llm_classifier.py`

### Etapa 5: Análisis de negocio (3–4 días)
- **Ranking de problemas:** volumen × severidad × tendencia.
- **Causalidad aproximada:** ¿cuánto baja la nota cuando el pedido llega tarde? (regresión con controles por categoría y región).
- **Vendedores y categorías problemáticos:** dónde se concentran las quejas.
- **Estimación de impacto:** "Si se eliminan los retrasos de más de 7 días, la nota media sube de X a Y y la proporción de clientes insatisfechos baja Z puntos."
- **Alertas:** detectar subidas anormales de un tema por semana (z-score o detección de anomalías simple).
- Notebook: `05_business_insights.ipynb`

### Etapa 6: Dashboard (4–5 días)
- **Streamlit** + **Plotly**, leyendo los resultados ya procesados (sin llamar al LLM en vivo, salvo en la pestaña de demo).
- Despliegue gratuito en **Streamlit Community Cloud**, con un link en el README.

### Etapa 7: Presentación (2–3 días)
- README tipo informe ejecutivo (ver sección 6).
- Video corto (2–3 minutos) recorriendo el dashboard.
- Publicación en LinkedIn con el hallazgo principal y un gráfico.

**Duración total estimada:** 4–6 semanas dedicándole tiempo parcial.

---

## 4. Estructura del repositorio

```
review-intelligence/
├── README.md                  # Informe ejecutivo + link al dashboard + capturas
├── pyproject.toml             # Dependencias
├── .env.example               # GEMINI_API_KEY= (nunca subir el .env real)
├── .gitignore                 # data/, .env, caché
│
├── data/
│   ├── raw/                   # CSV originales de Olist (no se suben a git)
│   ├── interim/               # Datos limpios
│   ├── processed/             # Reseñas clasificadas (parquet)
│   └── labeled/               # Tus ~300 reseñas etiquetadas a mano (sí se suben)
│
├── notebooks/
│   ├── 01_eda.ipynb
│   ├── 02_baseline.ipynb
│   ├── 03_topic_discovery.ipynb
│   ├── 04_llm_evaluation.ipynb
│   └── 05_business_insights.ipynb
│
├── src/
│   ├── config.py              # Rutas, taxonomía, parámetros
│   ├── data/
│   │   ├── load.py            # Carga a DuckDB
│   │   └── clean.py
│   ├── features/
│   │   └── embeddings.py
│   ├── classify/
│   │   ├── baseline.py        # TF-IDF + LogReg
│   │   ├── prompts.py         # Prompt y esquema JSON
│   │   └── llm_classifier.py  # Lotes + caché + reintentos
│   ├── evaluate/
│   │   └── metrics.py
│   └── insights/
│       ├── impact.py          # Estimación de impacto
│       └── alerts.py          # Detección de picos
│
├── app/
│   ├── Home.py                # Streamlit (página principal)
│   └── pages/
│       ├── 1_Resumen.py
│       ├── 2_Temas.py
│       ├── 3_Operaciones.py
│       ├── 4_Explorador.py
│       └── 5_Demo_en_vivo.py
│
├── reports/
│   └── figures/               # Gráficos para el README
│
└── tests/
    ├── test_clean.py
    └── test_prompts.py        # Valida que el JSON del LLM cumpla el esquema
```

---

## 5. Herramientas

| Área | Herramienta | Para qué |
|---|---|---|
| Datos | **pandas / polars**, **DuckDB** | Limpieza y SQL sobre los CSV |
| NLP clásico | **scikit-learn** | Línea base TF-IDF + LogReg |
| Embeddings | **sentence-transformers** | Representación multilingüe |
| Temas | **BERTopic** | Descubrir temas sin etiquetas |
| LLM | **API de Gemini** (Flash-Lite y Flash) | Clasificación estructurada |
| Validación | **pydantic** | Validar el JSON que devuelve el LLM |
| Estadística | **statsmodels** | Regresión de impacto de los retrasos |
| Visualización | **Plotly** | Gráficos interactivos |
| Dashboard | **Streamlit** | App web desplegada |
| Calidad | **pytest**, **ruff**, GitHub Actions | Tests y lint automáticos |
| Extra opcional | **Docker**, **MLflow** | Reproducibilidad y registro de experimentos |

---

## 6. Dashboard final

### Página 1: Resumen ejecutivo
- **KPIs arriba:** nota media, % de reseñas negativas, tema #1 de quejas y su variación respecto al mes anterior.
- **Top 3 problemas** con su volumen, severidad y tendencia (flecha ↑↓).
- **Recuadro de recomendación:** "Prioridad 1: retrasos de entrega en la región Norte. Impacto estimado: +0,4 en la nota media."

### Página 2: Temas y sentimiento
- Gráfico de barras: cantidad de reseñas por tema, separadas por sentimiento.
- Serie de tiempo semanal de cada tema, con las **alertas marcadas** en los picos.
- Filtros: fechas, categoría de producto, estado (región).

### Página 3: Operaciones (el puente entre el texto y el negocio)
- **Días de retraso vs. nota media:** el gráfico estrella del proyecto.
- Mapa de Brasil por estado con el % de quejas por entrega.
- Ranking de **vendedores con más quejas** (normalizado por volumen de ventas).
- Categorías de producto con más reclamos por "producto distinto al anunciado".

### Página 4: Explorador de reseñas
- Tabla buscable: reseña original, **resumen traducido al español**, temas, sentimiento y severidad.
- Ejemplos representativos de cada tema (las voces reales de los clientes).

### Página 5: Demo en vivo
- Un cuadro de texto donde el visitante escribe una reseña y ve la clasificación al instante.
- Es lo que más impresiona en una entrevista.

### Página extra: Calidad del modelo
- F1 por tema del LLM vs. la línea base, matriz de confusión, costo total del procesamiento y ejemplos de errores. Demuestra rigor.

---

## 7. README (estructura de informe ejecutivo)

1. **Problema** (2 líneas)
2. **Resultado principal** con un número: *"Los pedidos con más de 7 días de retraso tienen 3,2 veces más reseñas negativas"*
3. **Link al dashboard** + GIF o captura
4. **Enfoque** (diagrama simple del pipeline)
5. **Resultados del modelo** (tabla LLM vs. línea base, costo)
6. **Recomendaciones de negocio** (3 puntos)
7. **Limitaciones y próximos pasos**
8. **Cómo ejecutarlo** (`uv sync`, `uv run python -m src.data.load`, `uv run streamlit run app/Home.py`)

---

## 8. Checklist de "qué me diferencia"

- [ ] Problema de negocio claro desde la primera línea
- [ ] Comparación del LLM con una línea base clásica
- [ ] Conjunto de prueba etiquetado a mano y métricas por tema
- [ ] Costo del LLM documentado (pensar como empresa)
- [ ] Conexión entre texto y datos operativos (retrasos, vendedores)
- [ ] Impacto estimado en métricas de negocio
- [ ] Dashboard desplegado con demo en vivo
- [ ] Código limpio con tests y CI
