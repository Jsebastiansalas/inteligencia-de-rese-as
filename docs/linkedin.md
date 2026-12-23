# Publicación para LinkedIn

Imagen: `reports/figures/06_dashboard_resumen.png`, o el video. Cambia los textos entre corchetes.

---

Solo el 2,9 % de los pedidos llegaba con más de una semana de retraso. Pero 8 de cada 10 de esas reseñas eran malas.

Analicé unas 98.000 reseñas reales de Olist, un marketplace brasileño, para responder algo que cualquier e-commerce necesita saber: ¿qué arreglamos primero?

Lo que encontré:

📦 Evitar esos retrasos bajaría las malas reseñas del 12,7 % al 10,8 %.
🏪 51 de 3.078 vendedores reciben el 13 % de las reseñas, pero el 20 % de las malas.
🔔 Una alerta semanal simple habría señalado dos crisis, en diciembre de 2017 y marzo de 2018.

También uso Gemini para leer las quejas en portugués, detectar sus problemas y resumirlas en español. Cuesta unos 0,18 dólares por cada 1.000 reseñas. En 52 reseñas que etiqueté a mano, con más quejas de lo normal, acertó el sentimiento en el 85 %, frente al 65 % de un modelo clásico.

Lo que más me enseñó: etiqueté los problemas dos veces, a ciegas, y mis dos rondas solo coincidieron con un F1 de 0,60. Gemini logró 0,54. Antes de culpar al modelo, hay que medir la referencia.

Son estimaciones con datos observados, no un experimento. En una empresa, el siguiente paso sería probarlo con un piloto.

Herramientas: Python, DuckDB, scikit-learn, BERTopic, Gemini y Streamlit.

🔗 Dashboard: https://inteligencia-de-rese-as-dzvm9mumq789uecpoqbjzn.streamlit.app

¿Qué hace tu empresa con las reseñas que recibe?

#DataScience #NLP #Python #Ecommerce
