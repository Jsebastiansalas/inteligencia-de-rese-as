# Plan técnico 001: pedidos en riesgo de retraso

- **Estado:** versión 2, aprobada el 23 de diciembre de 2026. Sigue la versión 2 de la especificación
- **Especificación:** [spec.md](spec.md) (aprobada). Los números R y A se refieren a ella.
- **Tareas:** [tasks.md](tasks.md)

**Meta:** saber si revisar los pedidos a los 7 días detecta más fallos de entrega que decidir al comprar y, solo
entonces, mostrarlo en el dashboard con un simulador de costos. El método será una regla o un modelo, el que lo merezca.

**Cómo:** un paquete nuevo, `src/risk`, prepara los pedidos, calcula lo que se sabía cada día, simula mes a mes y
aplica la puerta R10. Si pasa, exporta archivos pequeños que lee la página «Riesgo».

**Herramientas:** las que ya usa el proyecto: DuckDB, pandas, scikit-learn, Streamlit, Plotly y pytest.

## 1. Restricciones para todas las tareas

- Ninguna dependencia nueva.
- `SEED = 42` en todo lo que use azar.
- Las pruebas usan datos inventados: GitHub Actions no tiene los CSV de Olist.
- Textos en español, sin rayas largas ni cifras sin fuente. Líneas de 100 caracteres como en el resto de `src`.
- Nadie mira el acierto en marzo a agosto de 2018 antes de la tarea 7.
- El código de la versión 1 se adapta, no se duplica. Sus resultados quedan en `decisions.md` y en el historial de git.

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
| `src/risk/reasons.py` | Motivos de cada pedido, solo si gana un modelo (R13) |
| `app/views/risk.py` | La página (R12 a R17) |
| `notebooks/06_delay_risk.ipynb` | El análisis explicado, con sus límites (R24) |
| `tests/test_risk_*.py` | Una prueba por cada criterio A |

`costs.py`, `reasons.py`, la exportación y la página solo se crean si se supera la segunda puerta de R10.

## 3. Pedidos y fallo

`load_orders()` lee la base y devuelve una fila por pedido. `label_orders()` aplica la sección 4 de la especificación:

- `limite` = fecha prometida + 7 días.
- `fallo` = no hay fecha de entrega, o es posterior a `limite`.
- `llego` = tiene fecha de entrega. Separa «llegó tarde» de «nunca llegó» (R9).
- `revision` = día de la compra + 7 días.
- `limite_envio` = plazo del vendedor para entregar el primer producto al transportista.
- `sin_despachar` = sin fecha de transportista, o con fecha igual o posterior a `revision`.
- `entregado` = con fecha de entrega anterior a `revision`. Esos pedidos ya no se pueden salvar ni lo necesitan.

La distancia es en línea recta entre los centros de los códigos postales de vendedor y cliente. Sale de
`olist_geolocation_dataset.csv`, ya cargado en la base. El centro es la mediana de
sus coordenadas, porque algunas están mal registradas.

## 4. Variables

Para un pedido cuya revisión es el día *t*. En negrita, lo nuevo de la versión 2:

| Grupo | Variables |
|---|---|
| Del pedido | Plazo prometido, día de la semana, precio, flete, número de productos, peso, volumen, distancia, mismo estado, estado del cliente y categoría |
| Fallos conocidos | Tasa de fallos nacional, del estado, de la ruta, del vendedor y de la categoría |
| Atraso de estos días | Parte de los pedidos con fecha prometida en los últimos 14 días que ayer seguían sin llegar: nacional, estado y ruta |
| Vendedor | Pedidos en los últimos 7 y 90 días, y días medios hasta entregar el paquete al transportista |
| **Estado del pedido** | Sin despachar, días vencidos del límite de envío y días desde que se despachó |
| **Cola del vendedor** | De sus pedidos comprados entre 7 y 30 días antes de la revisión, qué parte sigue sin despachar |
| **Margen que queda** | Días hasta la fecha prometida menos los que tarda de media la ruta, desde el transportista hasta el cliente |

**Regla contra las trampas.** Cada historial mira una ventana que termina en *t* − 1 y usa la fecha en que el dato
**se supo**, no la de compra:

| Dato | Cuándo se supo |
|---|---|
| Un pedido falló o no | El día de su `limite`, en ambos casos |
| Un pedido sigue atrasado | Cada día posterior a la fecha prometida sin entrega |
| Tardanza del vendedor o de la ruta | El día en que ocurrió la entrega al transportista o al cliente |
| Un pedido sigue sin despachar | Cada día posterior a la compra sin entrega al transportista |

Las funciones de `features.py` reciben el día de referencia: la compra para la regla de la compra y la revisión para
todo lo demás. La prueba de las trampas se repite con ambos.

Los éxitos se conocen antes que los fallos. Contarlos en cuanto llegan haría parecer que todo va mejor de lo que va;
por eso ambos esperan al `limite`. El «atraso de estos días» compensa esa espera y avisa antes de una crisis.

**Tasas con pocos datos.** Ventana de 90 días y acercamiento a la media nacional:
`(fallos + 50 × media) / (pedidos + 50)`. Un vendedor sin historial recibe la media nacional.

## 5. Modelos y reglas

| Candidato | Configuración fija |
|---|---|
| `regla_compra` | Fallos recientes de la ruta, el día de la compra. Es la ganadora de la versión 1 y la vara de la segunda puerta |
| `regla_ruta`, `regla_vendedor` y `regla_plazo` | Primero los pedidos sin despachar. Orden: fallos de la ruta, fallos del vendedor, o días vencidos del límite de envío y luego fallos de la ruta |
| Regresión logística | `C=0.1`, variables escaladas, logaritmo en precio, flete, peso, volumen y distancia |
| Árboles potenciados | `HistGradientBoostingClassifier`: 300 pasos, velocidad 0,05, 15 hojas, mínimo 100 pedidos por hoja, sin parada anticipada |

Los modelos solo ven pedidos aún no entregados en su revisión; los entregados quedan al final de la lista en todas las
opciones, menos en `regla_compra`, que ese dato no lo conoce. Se entrena una vez por mes de compra, con todos los pedidos desde enero de 2017 cuyo `limite` sea anterior al día 1 (R4).

**Elección con octubre de 2017 a febrero de 2018.** Primero, la regla que más fallos detecta al atender el
10 %. Después, la regresión salvo que los árboles la superen por 2 puntos o más. Por último, la primera puerta: el modelo
solo se queda si supera a la regla en las tres condiciones. Se permiten como máximo **tres variantes** nuevas, escritas en
`decisions.md` antes de probarlas y anotadas aunque fallen.

**Congelación.** La elección se escribe en `src/risk/run.py` antes de abrir los meses reservados. `reserve` guarda junto
al resultado una huella del código y la configuración. Si alguien la cambia después, el comando se niega a reemplazarlo.

## 6. Evaluación

- **Atender el N %:** cada día, los `ceil(pedidos × N / 100)` con más riesgo. Los empates se resuelven por el
  identificador del pedido, que es aleatorio.
- **Azar:** los fallos que se esperan al elegir la misma cantidad sin mirar, calculados día a día.
- **Intervalo del 95 %:** 2.000 remuestreos de semanas completas. Las dos opciones comparadas usan siempre las mismas
  semanas.
- **Puerta:** `gate(pred, a, b)` devuelve las tres condiciones de R10 por separado, para mostrar cuál falló. Se usa en
  las dos comparaciones.

Resultados completos en `data/processed/risk/`, que no se sube a GitHub.

## 7. Página y simulador (solo si se supera la segunda puerta)

Archivos publicados en `app/data`:

- **`risk_curve.parquet`**: por mes y para cada N de 5 a 50, de 5 en 5: pedidos, atendidos, fallos y detectados por el
  método elegido, la regla de la compra y el azar, separando los que llegaron tarde de los que nunca llegaron.
- **`risk_orders.parquet`**: los 10 pedidos con más riesgo de cada día reservado: día, puesto, estados, categoría,
  distancia redondeada a 50 km, días que quedaban, hasta tres motivos y qué pasó. No lleva probabilidades, porque no
  se ha comprobado que estén bien calibradas.

**Motivos.** Si gana la regla, son sus propios datos: «sin despachar», «límite de envío vencido hace 3 días» y «esta ruta
falló en el 12 % de los pedidos recientes». Si gana un modelo, para cada grupo de variables se cambia su valor por el típico y se mide cuánto baja el riesgo. Se
muestran los tres que más lo bajan, en una frase con su dato. Explican al modelo, no la causa del retraso.

**Cuentas por cada 1.000 pedidos:**

```
evitados       = tarde detectados × parte evitada
malas menos    = evitados × efecto              (el de effects.parquet, 0,68)
costo          = atendidos × costo por pedido
neto           = malas menos × pérdida − costo
sale a cuenta  = costo / malas menos            (sin valor si malas menos es 0)
```

**Orden de la página:** conclusión, comparación con la regla de la compra y el azar, simulador, pedidos de un día y límites. El menú pone
«Riesgo» después de «Entregas».

## 8. Lo que la especificación no dice y puede fallar

| Caso | Qué debe pasar | Tarea |
|---|---|---|
| Vendedor sin historial | Recibe la media nacional, no riesgo 0 | 3 |
| Producto sin peso o código postal sin coordenadas | El pedido se predice igual | 4 |
| Día con un solo pedido | Se atiende ese pedido | 5 |
| Mes o día sin ningún fallo | «Sin fallos», sin división por cero | 5 |
| Despachado el mismo día de la revisión | Cuenta como sin despachar: esa mañana no se sabía | 6B |
| Día con más entregados que pendientes | Nunca se atiende un entregado si queda alguno pendiente | 6C |
| Costo 0 en el simulador | Sale a cuenta desde R$ 0, sin error | 8 |

## 9. Forma de trabajo

- Esta función se hace en la rama `riesgo-de-retraso`, con un commit local por tarea. **Nada se sube a GitHub** hasta
  que lo pidas.
- Lo programo yo en esta sesión, tarea por tarea: cada una depende de la anterior.
