# Guion del video (unos 2 minutos y medio)

Antes de grabar: abre el dashboard, cierra las notificaciones y pon la ventana a pantalla completa. No
muestres el archivo `.env`. Prueba la demo una vez justo antes, porque Gemini a veces está saturado.

| Tiempo | En pantalla | Qué decir |
|---|---|---|
| 0:00–0:20 | **Resumen**, arriba | "Un e-commerce recibe miles de reseñas y nadie puede leerlas todas. Analicé unas 98.000 reseñas reales de un marketplace brasileño para responder una pregunta: ¿qué conviene arreglar primero?" |
| 0:20–0:50 | **Resumen**, gráfico y simulador. Mueve el control de más de 7 días de 0 a 100 % | "Si el pedido llega a tiempo, el 9 % de las reseñas son malas. Si llega más de una semana tarde, el 79 %. Esos retrasos son solo el 2,9 % de las entregas. Evitarlos bajaría las malas reseñas del 12,7 al 10,8 %." |
| 0:50–1:15 | **Problemas** | "Con Gemini clasifiqué más de 14.000 quejas por problema. La principal es que el pedido no llegó, y ya va bajando. En cambio, los productos equivocados van en aumento. Es orientativo: en una muestra que etiqueté a mano, con más quejas de lo normal, el modelo acierta el sentimiento en el 85 %. Separar los problemas es más difícil, incluso para mí cuando etiqueté dos veces las mismas reseñas." |
| 1:15–1:35 | **Vendedores** | "No hace falta revisar a los 3.000 vendedores. Hay 51 que reciben el 13 % de las reseñas, pero el 20 % de las malas." |
| 1:35–2:05 | **Demo en vivo**, ejemplo "Varios problemas" | "Aquí escribo una reseña en portugués y el modelo detecta los problemas y la gravedad, y la resume en español. Clasificar mil reseñas cuesta unos 18 centavos de dólar." |
| 2:05–2:30 | **Resumen** | "Usé Python, DuckDB, scikit-learn, BERTopic, Gemini y Streamlit. El código está en mi GitHub. Gracias por ver el video." |

**Si la demo falla mientras grabas:** pasa a la página **Reseñas** y busca "reembolso". Muestra lo mismo sin
llamar a Gemini.
