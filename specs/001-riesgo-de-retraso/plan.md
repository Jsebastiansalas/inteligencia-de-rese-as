# Plan técnico 001: pedidos en riesgo de retraso

- **Estado:** aprobado el 23 de diciembre de 2026
- **Especificación:** [spec.md](spec.md) (aprobada). Los números R y A se refieren a ella.
- **Tareas:** [tasks.md](tasks.md)

**Meta:** saber si un modelo detecta los fallos de entrega mejor que una regla simple y, solo entonces, mostrarlo
en el dashboard con un simulador de costos.

**Cómo:** un paquete nuevo, `src/risk`, prepara los pedidos, calcula lo que se sabía cada día, simula mes a mes y
aplica la puerta R10. Si pasa, exporta archivos pequeños que lee la página «Riesgo».

**Herramientas:** las que ya usa el proyecto: DuckDB, pandas, scikit-learn, Streamlit, Plotly y pytest.

## 1. Restricciones para todas las tareas

- Ninguna dependencia nueva.
- `SEED = 42` en todo lo que use azar.
- Las pruebas usan datos inventados: GitHub Actions no tiene los CSV de Olist.
- Textos en español, sin rayas largas ni cifras sin fuente. Líneas de 100 caracteres como en el resto de `src`.
- Nadie mira el acierto en marzo a agosto de 2018 antes de la tarea 7.

## 2. Archivos

| Archivo | Responsabilidad |
|---|---|
| `src/config.py` (cambia) | Rutas nuevas y tabla `geolocation` |
| `src/risk/orders.py` | Una fila por pedido, con su fallo (R1) |
| `src/risk/features.py` | Variables con lo que se sabía ese día (R2, R3) |
| `src/risk/backtest.py` | Reglas, modelos y simulación mes a mes (R4, R5, R7) |
| `src/risk/evaluate.py` | Fallos detectados, intervalos y puerta (R8 a R10) |
| `src/risk/run.py` | Comandos `develop`, `reserve` y `export` (R6, R22) |
| `src/risk/costs.py` | Cuentas del simulador, sin scikit-learn (R18 a R20) |
| `src/risk/reasons.py` | Motivos de cada pedido (R13) |
| `app/views/risk.py` | La página (R12 a R17) |
| `notebooks/06_delay_risk.ipynb` | El análisis explicado, con sus límites (R24) |
| `tests/test_risk_*.py` | Una prueba por cada criterio A |

`costs.py`, `reasons.py`, la exportación y la página solo se crean si el modelo pasa.

## 3. Pedidos y fallo

`load_orders()` lee la base y devuelve una fila por pedido. `label_orders()` aplica la sección 4 de la especificación:

- `limite` = fecha prometida + 7 días.
- `fallo` = no hay fecha de entrega, o es posterior a `limite`.
- `llego` = tiene fecha de entrega. Separa «llegó tarde» de «nunca llegó» (R9).

La distancia es en línea recta entre los centros de los códigos postales de vendedor y cliente. Sale de
`olist_geolocation_dataset.csv`, que ya está descargado pero aún no se carga en la base. El centro es la mediana de
sus coordenadas, porque algunas están mal registradas.

## 4. Variables

Para un pedido comprado el día *t*:

| Grupo | Variables |
|---|---|
| Del pedido | Plazo prometido, día de la semana, precio, flete, número de productos, peso, volumen, distancia, mismo estado, estado del cliente y categoría |
| Fallos conocidos | Tasa de fallos nacional, del estado, de la ruta, del vendedor y de la categoría |
| Atraso de estos días | Parte de los pedidos con fecha prometida en los últimos 14 días que ayer seguían sin llegar: nacional, estado y ruta |
| Vendedor | Pedidos en los últimos 7 y 90 días, y días medios hasta entregar el paquete al transportista |
| Margen | Plazo prometido menos los días que tardó de media esa ruta |

**Regla contra las trampas.** Cada historial mira una ventana que termina en *t* − 1 y usa la fecha en que el dato
**se supo**, no la de compra:

| Dato | Cuándo se supo |
|---|---|
| Un pedido falló o no | El día de su `limite`, en ambos casos |
| Un pedido sigue atrasado | Cada día posterior a la fecha prometida sin entrega |
| Tardanza del vendedor o de la ruta | El día en que ocurrió la entrega al transportista o al cliente |

Los éxitos se conocen antes que los fallos. Contarlos en cuanto llegan haría parecer que todo va mejor de lo que va;
por eso ambos esperan al `limite`. El «atraso de estos días» compensa esa espera y avisa antes de una crisis.

**Tasas con pocos datos.** Ventana de 90 días y acercamiento a la media nacional:
`(fallos + 50 × media) / (pedidos + 50)`. Un vendedor sin historial recibe la media nacional.

## 5. Modelos y reglas

| Candidato | Configuración fija |
|---|---|
| Regla estado, regla ruta y regla vendedor | Ordenan por su tasa de fallos conocidos |
| Regresión logística | `C=0.1`, variables escaladas, logaritmo en precio, flete, peso, volumen y distancia |
| Árboles potenciados | `HistGradientBoostingClassifier`: 300 pasos, velocidad 0,05, 15 hojas, mínimo 100 pedidos por hoja, sin parada anticipada |

Se entrena una vez por mes, con todos los pedidos desde enero de 2017 cuyo `limite` sea anterior al día 1 (R4).

**Elección con octubre de 2017 a febrero de 2018.** Se elige la regla que más fallos detecta al atender el 10 %, y la
regresión salvo que los árboles la superen por 2 puntos o más. Se permiten como máximo **cinco variantes** de
variables o configuración, y todas quedan anotadas en `decisions.md`, también las que no funcionen.

**Congelación.** La elección se escribe en `src/risk/run.py` antes de abrir los meses reservados. `reserve` guarda junto
al resultado una huella del código y la configuración. Si alguien la cambia después, el comando se niega a reemplazarlo.

## 6. Evaluación

- **Atender el N %:** cada día, los `ceil(pedidos × N / 100)` con más riesgo. Los empates se resuelven por el
  identificador del pedido, que es aleatorio.
- **Azar:** los fallos que se esperan al elegir la misma cantidad sin mirar, calculados día a día.
- **Intervalo del 95 %:** 2.000 remuestreos de semanas completas. Modelo y regla usan siempre las mismas semanas.
- **Puerta:** `gate()` devuelve las tres condiciones de R10 por separado, para mostrar cuál falló.

Resultados completos en `data/processed/risk/`, que no se sube a GitHub.

## 7. Página y simulador (solo si pasa)

Archivos publicados en `app/data`:

- **`risk_curve.parquet`**: por mes y para cada N de 5 a 50, de 5 en 5: pedidos, atendidos, fallos y detectados por el
  modelo, la regla y el azar, separando los que llegaron tarde de los que nunca llegaron.
- **`risk_orders.parquet`**: los 10 pedidos con más riesgo de cada día reservado: día, puesto, estados, categoría,
  distancia redondeada a 50 km, plazo, tres motivos y qué pasó. No lleva la probabilidad, porque no se ha
  comprobado que esté bien calibrada.

**Motivos.** Para cada grupo de variables se cambia su valor por el típico y se mide cuánto baja el riesgo. Se
muestran los tres que más lo bajan, en una frase con su dato. Explican al modelo, no la causa del retraso.

**Cuentas por cada 1.000 pedidos:**

```
evitados       = tarde detectados × parte evitada
malas menos    = evitados × efecto              (el de effects.parquet, 0,68)
costo          = atendidos × costo por pedido
neto           = malas menos × pérdida − costo
sale a cuenta  = costo / malas menos            (sin valor si malas menos es 0)
```

**Orden de la página:** conclusión, comparación con regla y azar, simulador, pedidos de un día y límites. El menú pone
«Riesgo» después de «Entregas».

## 8. Lo que la especificación no dice y puede fallar

| Caso | Qué debe pasar | Tarea |
|---|---|---|
| Vendedor sin historial | Recibe la media nacional, no riesgo 0 | 3 |
| Producto sin peso o código postal sin coordenadas | El pedido se predice igual | 4 |
| Día con un solo pedido | Se atiende ese pedido | 5 |
| Mes o día sin ningún fallo | «Sin fallos», sin división por cero | 5 |
| Costo 0 en el simulador | Sale a cuenta desde R$ 0, sin error | 8 |

## 9. Forma de trabajo

- Los arreglos pendientes del dashboard van primero, en su propio commit en `main`.
- Esta función se hace en la rama `riesgo-de-retraso`, con un commit local por tarea. **Nada se sube a GitHub** hasta
  que lo pidas.
- Lo programo yo en esta sesión, tarea por tarea: cada una depende de la anterior.
