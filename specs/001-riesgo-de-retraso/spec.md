# Especificación 001: pedidos en riesgo de retraso

- **Estado:** aprobada el 23 de diciembre de 2026
- **Fecha:** 23 de diciembre de 2026
- **Siguiente paso:** [plan.md](plan.md) y [tasks.md](tasks.md)

## 1. Por qué

El proyecto ya estima cuánto pesan los retrasos largos en las malas reseñas. Pero lo explica cuando ya pasó. La empresa necesita saber **qué pedidos de hoy conviene atender** y **si le sale a cuenta**.

**Quién lo usa:** la persona de operaciones que cada noche decide qué pedidos vigilar al día siguiente.

**Qué decide con esto:** a qué pedidos dedicar un esfuerzo limitado, y cuánto puede gastar en cada uno.

## 2. Qué dicen los datos

Consultado en la base del proyecto antes de escribir esta especificación:

| Hecho | Consecuencia |
|---|---|
| De los pedidos entregados, los que llegan más de 7 días tarde van del 0,6 % (junio de 2018) al 9,3 % (marzo de 2018) | Un solo resultado medio engaña: hay que medir mes a mes |
| De los 98.191 pedidos que cuentan (sección 4), 2.862 llegaron más de 7 días tarde y 1.721 nunca constan como entregados | Dejarlos fuera escondería más de un tercio de los fallos |
| La mitad de los pedidos entregados tarda 31 días o más en llegar al límite (fecha prometida más 7 días) | El modelo no puede aprender de los pedidos recientes: su resultado aún no se conocía |
| Entre enero de 2017 y febrero de 2018, los retrasos largos fueron el 7,7 % en Río de Janeiro y el 1,5 % en São Paulo | Una regla tan simple como mirar el estado ya acierta algo: es el rival a batir |
| Los meses de desarrollo tienen 1.854 fallos y los reservados 1.657 (sección 5) | Hay casos suficientes para comparar; junio de 2018, con un 1,4 % de fallos, será el mes más incierto |
| 1.278 de 98.666 pedidos tienen más de un vendedor | Hay que definir qué vendedor cuenta |

## 3. Objetivos

- **O1.** Ordenar los pedidos de cada día por riesgo, usando solo lo que se sabía ese día.
- **O2.** Demostrar con meses no usados para ajustar el modelo si supera a una regla simple.
- **O3.** Convertir ese acierto en dinero con los costos que escriba quien lo usa.

### Fuera de alcance

- Predecir pedidos nuevos en vivo o conectarse a un sistema real. El dashboard muestra una simulación histórica.
- Predecir cuántos días tardará cada pedido.
- Medir si llamar al transportista funciona: Olist no registra ninguna intervención.
- Agregar dependencias nuevas.

### Lo que sería un fracaso aunque funcione

- Un resultado bueno porque el modelo vio información del futuro.
- Una página llamativa sobre un modelo que no supera a la regla simple.
- Presentar como reales costos inventados.

## 4. Definiciones

- **Fallo de entrega:** 7 días después de la fecha prometida, el cliente seguía sin el pedido. Incluye los que
  llegaron más tarde y los que nunca llegaron. Un pedido que llega justo 7 días tarde no es fallo.
- **Pedidos que cuentan:** los que tienen fecha prometida y al menos un producto. Se excluyen los cancelados y no
  disponibles, y los marcados como entregados sin fecha de entrega.
- **Momento de la decisión:** el cierre del día de la compra. Del pedido se usan sus datos de compra. Del
  historial, solo lo ocurrido hasta el día anterior.
- **Atender el 10 %:** elegir cada día el 10 % de pedidos con más riesgo, redondeando hacia arriba.
- **Fallos detectados:** de todos los fallos del periodo, qué parte estaba entre los pedidos atendidos. Elegir al
  azar detecta cerca del 10 %.
- **Vendedor del pedido:** el del primer producto, igual que en el resto del proyecto.

## 5. Requisitos

Cada requisito tiene un número. El plan, las tareas y las pruebas lo citarán.

### Datos sin trampas

- **R1.** El sistema debe marcar cada pedido como fallo o no según la sección 4.
- **R2.** El sistema no debe usar datos que se conocen después de la compra: aprobación del pago, entrega al
  transportista, entrega al cliente, límite de envío, estado final ni reseña.
- **R3.** Cuando calcule un historial (del vendedor, del estado o de la ruta), el sistema debe contar solo lo que
  se sabía antes del día de la compra.
- **R4.** Cuando entrene para un mes, el sistema debe usar solo pedidos cuya fecha prometida más 7 días sea
  anterior al primer día de ese mes.

### Evaluación

- **R5.** El sistema debe simular el paso del tiempo: para cada mes, entrenar con el pasado y predecir ese mes.
- **R6.** Las decisiones sobre variables y modelo deben tomarse con octubre de 2017 a febrero de 2018. Marzo a
  agosto de 2018 se reservan y se evalúan **una sola vez**, con todo ya fijado y anotado.
- **R7.** El rival debe ser la mejor de tres reglas simples: tasa reciente de fallos del estado del cliente, de la
  ruta (estado del vendedor a estado del cliente) o del vendedor. Se elige con los meses de desarrollo.
- **R8.** El informe debe dar los fallos detectados al atender el 10 %, del modelo y de la regla, en total y por
  mes, con un intervalo del 95 % que remuestree semanas completas.
- **R9.** El informe debe separar los fallos que llegaron tarde de los que nunca llegaron.

### Puerta de decisión

- **R10.** El modelo pasa solo si, en los meses reservados y atendiendo el 10 %, cumple las tres condiciones:
  1. detecta al menos **5 puntos porcentuales** más de fallos que la regla;
  2. el intervalo del 95 % de esa diferencia queda por encima de 0;
  3. supera a la regla en al menos **4 de los 6 meses**.
- **R11.** Si no pasa, no se crea la página. El resultado se publica igual, y tú decides cómo seguir.

### Página «Riesgo» (solo si pasa)

- **R12.** La página debe responder primero cuántos fallos se detectan atendiendo una parte de los pedidos, junto
  al resultado de la regla y al del azar.
- **R13.** Debe mostrar los pedidos con más riesgo de un día elegido, con sus motivos principales y con lo que pasó
  de verdad, aciertos y errores por igual.
- **R14.** Debe decir que es una simulación con pedidos de 2018, no una predicción en vivo.
- **R15.** No debe publicar identificadores de pedido, cliente o vendedor, ni ciudades o códigos postales.

### Simulador de costos (solo si pasa)

- **R16.** Quien lo usa debe poder elegir: parte de los pedidos que atiende, costo de atender un pedido, parte de
  los fallos atendidos que logra evitar y pérdida por cada mala reseña. Los montos van en reales.
- **R17.** Los valores iniciales deben aparecer marcados como ejemplos.
- **R18.** Debe mostrar fallos evitados, malas reseñas evitadas, costo, resultado neto y **a partir de qué pérdida
  por mala reseña sale a cuenta**.
- **R19.** Las malas reseñas evitadas deben usar el efecto ya estimado en el proyecto, solo sobre los fallos que
  llegaron tarde. Para los que nunca llegaron no hay efecto estimado: se cuentan aparte, sin darles valor.
- **R20.** Si no se evita ningún fallo o la pérdida es 0, debe explicarlo en vez de mostrar un cálculo sin sentido.

### Calidad

- **R21.** El dashboard debe leer resultados ya calculados, sin cargar los datos originales ni entrenar.
- **R22.** Repetir el proceso con los mismos datos debe dar el mismo resultado.
- **R23.** La página debe seguir `DESIGN.md` y funcionar en móvil, con teclado y en alto contraste. El menú debe
  caber en una ventana de 1300 px con las nueve páginas.
- **R24.** El README debe contar el resultado y sus límites, sea bueno o malo.

## 6. Criterios de aceptación

| # | Dado | Cuando | Entonces | Cubre |
|---|---|---|---|---|
| A1 | Pedidos que llegan 7 y 8 días tarde, uno sin entregar y uno cancelado | se marcan | no fallo, fallo, fallo y excluido | R1 |
| A2 | Un pedido cualquiera | cambio todo lo que ocurre desde el día de su compra en adelante, salvo sus datos de compra | sus variables no cambian | R2, R3 |
| A3 | El entrenamiento de marzo de 2018 | reviso sus pedidos | ninguno tiene su límite el 1 de marzo o después | R4 |
| A4 | Un día con 25 pedidos | se atiende el 10 % | se eligen 3 | R8 |
| A5 | Tres resultados inventados, cada uno incumple una condición distinta de R10 | se aplica la puerta | ninguno pasa | R10 |
| A6 | 1.000 pedidos, 10 % atendidos a R$ 5, 20 fallos que llegaron tarde detectados, 50 % evitados y efecto de 0,68 | se calcula | costo R$ 500, 6,8 malas reseñas evitadas, sale a cuenta desde R$ 73,53 por mala reseña | R18, R19 |
| A7 | 0 % de fallos evitados | se calcula | un mensaje lo explica, sin división por cero | R20 |
| A8 | Los archivos publicados | se revisan sus columnas | no hay identificadores, ciudades ni códigos postales | R15 |
| A9 | Dos ejecuciones con los mismos datos | comparo los resultados | son iguales | R22 |
| A10 | Un equipo sin `data/raw` | abro la página | carga sin errores | R21 |

## 7. Caminos considerados

| Camino | A favor | En contra |
|---|---|---|
| **A. Simulación histórica precalculada (elegido)** | Demuestra el valor con resultados reales y encaja con el dashboard actual | No predice pedidos nuevos |
| B. Formulario que predice un pedido inventado | Vistoso e interactivo | No demuestra que acierte y obliga a publicar el modelo |
| C. Solo un notebook | Lo más rápido | La empresa no lo vería ni podría probar sus costos |

**Modelo:** se compararán una regresión logística y árboles potenciados (*gradient boosting*), ambos ya incluidos
en scikit-learn. Se usará la regresión, más fácil de explicar, salvo que los árboles detecten al menos 2 puntos más
de fallos en los meses de desarrollo.

## 8. Riesgos y límites que se dirán en público

- **Marzo de 2018 pesa mucho.** Fue una crisis de entregas y está en los meses reservados. Por eso R10 exige ganar
  también mes a mes. Al escribir esto ya se conocían las tasas mensuales de fallos, no el acierto de ningún modelo.
- **El modelo se entera tarde de una crisis**, porque el resultado de un pedido tarda semanas en saberse.
- **Los pedidos cancelados se excluyen sabiendo el final.** Ese día no se sabía. Son pocos (1.234), pero se dirá.
- **Evitar un fallo es un supuesto.** Los datos no dicen si atender un pedido lo salva.
- **El efecto sobre las reseñas es una estimación** con datos observados, no un experimento.

## 9. Decisiones que tomé por ti

Corrige la que no te convenza:

1. **Contar como fallo los pedidos que nunca llegaron**, además de los que llegaron más de 7 días tarde.
2. **Atender el 10 %** como punto de comparación.
3. **Exigir 5 puntos más que la regla.** Con menos, la mejora no compensa mantener un modelo.
4. **Predecir al cierre del día de la compra**, cuando más margen queda para actuar.

## 10. Cómo se trabajará

1. **Especificación** (este archivo): tu aprobación.
2. **Plan** (`plan.md`): archivos, variables, fórmulas y pruebas. Tu aprobación.
3. **Tareas** (`tasks.md`): pasos pequeños, cada uno con los requisitos que cumple.
4. **Código:** primero la prueba que falla, después lo mínimo para que pase.
5. **Puerta R10:** pausa y resultado, antes de crear la página.
6. **Cierre:** tabla con cada requisito y la prueba que lo demuestra.

Si algo obliga a cambiar un requisito, primero se cambia aquí y tú lo apruebas.
