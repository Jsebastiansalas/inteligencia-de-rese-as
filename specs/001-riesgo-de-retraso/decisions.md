# Decisiones y resultados 001: pedidos en riesgo de retraso

Cuaderno de la búsqueda del modelo. Las variantes se escriben aquí antes de probarlas, y se anotan todas.

## Meses de desarrollo: octubre de 2017 a febrero de 2018

31.396 pedidos y 1.854 fallos: 1.361 llegaron tarde y 493 nunca llegaron.

### Punto de partida

Parte de los fallos detectados al atender cada día el 10 % de los pedidos. Al azar sería el 10,2 %.

| Candidato | Total | Llegó tarde | Nunca llegó |
|---|---|---|---|
| Regla estado | 22,0 % | 24,5 % | 15,0 % |
| **Regla ruta** | **22,8 %** | 24,7 % | 17,6 % |
| Regla vendedor | 13,6 % | 13,7 % | 13,4 % |
| Regresión logística | 22,0 % | 23,6 % | 17,4 % |
| Árboles potenciados | 18,4 % | 19,6 % | 15,0 % |

- **El rival es la regla de la ruta.** Ningún modelo la supera: la regresión queda 0,9 puntos por debajo (IC 95 %:
  -2,8 a 1,5) y los árboles, 4,4 (IC 95 %: -8,5 a -0,8).
- **Por qué:** casi toda la señal es geográfica (fallos recientes del estado y de la ruta), y la regla ya la usa. El
  resto de las variables separa poco y los árboles las sobreaprovechan.

### Las cinco variantes permitidas

Escritas antes de ver sus resultados:

| # | Cambio | Motivo |
|---|---|---|
| V1 | Regresión solo con las variables que distinguen pedidos del mismo día: fallos y atraso de estado y ruta, fallos y despacho del vendedor, distancia, flete y plazo | Quitar ruido |
| V2 | V1 más los fallos y el atraso de la zona postal del cliente (tres primeras cifras) | Geografía más fina que el estado |
| V3 | Dos regresiones con las variables de V2, una para los que llegan tarde y otra para los que nunca llegan, sumando sus riesgos | Son problemas con causas distintas |
| V4 | Árboles pequeños con las variables de V2, obligados a que más fallos recientes nunca bajen el riesgo | Conservar las combinaciones sin tanto ruido |
| V5 | Media del puesto diario de la mejor regresión y de V4 | Dos modelos distintos suelen compensar sus errores |

### Resultado de las variantes

Fallos detectados al atender el 10 %, y diferencia con la regla de la ruta (22,8 %):

| # | Total | Llegó tarde | Nunca llegó | Diferencia (IC 95 %) | Meses ganados |
|---|---|---|---|---|---|
| V1 | 21,8 % | 23,4 % | 17,6 % | -1,0 (-2,7 a 1,5) | 2 de 5 |
| V2 | 20,7 % | 22,5 % | 15,8 % | -2,1 (-4,0 a 0,8) | 2 de 5 |
| V3 | 22,2 % | 24,0 % | 17,2 % | -0,6 (-2,7 a 2,4) | 2 de 5 |
| V4 | 18,5 % | 19,8 % | 14,8 % | -4,3 (-6,7 a -1,3) | 0 de 5 |
| V5 | 20,4 % | 22,0 % | 15,8 % | -2,4 (-4,9 a 0,7) | 2 de 5 |

**Conclusión:** con lo que se sabe el día de la compra, ningún modelo probado supera a una regla simple. Se agotaron
las cinco variantes y no se prueban más.

**Los meses reservados siguen cerrados.** Solo sirven limpios una vez, y ningún candidato justifica gastarlos. La
tarea 7 queda en pausa hasta decidir cómo seguir.

### Observación para decidir: mirar el pedido una semana después

Medido solo en los mismos meses y sin modelo. A los 7 días de la compra, el 12,2 % de los pedidos seguía sin salir
del vendedor. Falló el 17,4 % de ellos, y reúnen el 35,9 % de todos los fallos. Aún faltaban 20 días (mediana) para
la fecha prometida.

Es una exploración, no una prueba: atiende más pedidos que el 10 % de la regla y se vio después de saber que los
modelos fallaban. En febrero de 2018 reunió solo el 23,4 % de los fallos. Usarla exige cambiar en la especificación
el momento de la decisión, el requisito R2 y la regla rival.

## Versión 2: revisar a los 7 días de la compra

### Elección con los meses de desarrollo

Parte de los fallos detectados al atender el 10 % de los pedidos:

| Opción | Total | Llegó tarde | Nunca llegó |
|---|---|---|---|
| Azar | 10,2 % | | |
| Regla de la compra (versión 1) | 22,8 % | 24,7 % | 17,6 % |
| Regla ruta | 31,8 % | 29,1 % | 39,1 % |
| Regla vendedor | 30,7 % | 25,9 % | 44,0 % |
| **Regla plazo** | **32,3 %** | 29,5 % | 40,0 % |
| Regresión logística | 31,8 % | 28,5 % | 40,8 % |
| Árboles potenciados | 30,0 % | 25,8 % | 41,6 % |

- **Primera puerta, ¿modelo o regla?** Regla. La regresión queda 0,5 puntos por debajo (IC 95 %: -1,7 a 1,0) y los
  árboles, 2,3 (IC 95 %: -4,2 a 0,3). No se usa ninguna de las tres variantes permitidas: harían falta más de 5 puntos
  y en la versión 1 la mejor variante sumó 0,2.
- **Método congelado: `regla_plazo`.** Primero los pedidos sin despachar, por días vencidos del límite de envío y, si
  empatan, por los fallos recientes de su ruta.
- **Indicio para la segunda puerta:** la regla detecta 9,4 puntos más que decidir al comprar (IC 95 %: 3,3 a 16,5) y gana
  en 4 de los 5 meses. Es optimista, porque la idea salió de estos mismos meses. En febrero de 2018 pierde por 5,5.

### Resultado con los meses reservados

Abiertos una sola vez, el 23 de diciembre de 2026, con el método ya fijado en el commit `0471f99`. Son 39.713 pedidos y
1.657 fallos. Una segunda ejecución dio exactamente lo mismo (A9). Fallos detectados al atender el 10 %:

| Mes | Fallos | Azar | Regla de la compra | **Regla plazo (elegida)** | Regresión (informativa) |
|---|---|---|---|---|---|
| 2018-03 | 817 | 10,2 % | 28,8 % | 20,6 % | 27,3 % |
| 2018-04 | 261 | 10,2 % | 19,5 % | 26,1 % | 32,2 % |
| 2018-05 | 229 | 10,2 % | 12,7 % | 38,0 % | 34,5 % |
| 2018-06 | 83 | 10,2 % | 20,5 % | 30,1 % | 41,0 % |
| 2018-07 | 140 | 10,2 % | 18,6 % | 30,0 % | 30,7 % |
| 2018-08 | 127 | 10,2 % | 13,4 % | 36,2 % | 41,7 % |
| **Total** | **1.657** | **10,2 %** | **22,6 %** | **26,3 %** | **31,1 %** |

**Segunda puerta, ¿sirve esperar? No se supera.**

| Condición de R10 | Resultado | ¿Cumple? |
|---|---|---|
| Al menos 5 puntos más | 3,7 puntos | No |
| Intervalo del 95 % por encima de 0 | -3,1 a 13,1 | No |
| Gana en al menos 4 meses | 5 de 6 | Sí |

Por R11 no se crea la página ni el simulador.

**Por qué falla.** Marzo de 2018 reúne la mitad de los fallos (817 de 1.657) y ahí la regla elegida pierde por 8,2
puntos. Además, a los 7 días la mayoría de los pedidos que fallaron ya había salido del vendedor: el 85 % en marzo y entre
el 66 % y el 84 % en los demás meses. Ese límite no es exclusivo de marzo, así que por sí solo no explica su diferencia.

**Lo que se vio después de abrir, que ya no decide nada:**

- Sin marzo, la regla elegida detecta el 31,9 % y la de la compra, el 16,7 %. Quitar el mes malo tras verlo no vale
  como prueba.
- La regresión supera a la regla de la compra por 8,5 puntos (IC 95 %: 2,7 a 16,2) y a la regla elegida por 4,8
  (IC 95 %: 1,8 a 7,1). Quedó descartada en la primera puerta. Elegirla ahora sería escoger al ganador mirando la prueba
  final. Es una hipótesis para datos nuevos, no un resultado.
- En estos datos ya no quedan meses limpios para comprobarla.

## Cierre

Cerrada el 23 de diciembre de 2026 sin página ni simulador, como pide R11.

| Requisito | Cómo se demuestra | Estado |
|---|---|---|
| R1 | `test_failure_starts_on_the_eighth_day`, `test_excluded_orders` (A1) | Cumplido |
| R2, R3 | `test_future_does_not_change_features` (A2), `test_dispatched_on_review_day_is_not_known_yet` (A11), `test_result_counts_only_after_its_limit` | Cumplido |
| R4 | `test_training_ends_before_the_month` (A3) | Cumplido |
| R5 | `backtest`, un entrenamiento por mes; `test_model_learns_and_scores_every_order` | Cumplido |
| R6 | `test_develop_never_reads_reserved_months`, `test_reserve_refuses_a_different_choice`. Método fijado en `0471f99`, antes de abrir | Cumplido |
| R7 | `test_rules_put_undispatched_orders_first`, `test_overdue_rule_breaks_ties_with_the_route` | Cumplido |
| R8 | `test_attended_rounds_up_each_day`, `test_delivered_orders_go_last` (A4), `test_interval_of_identical_scores_is_zero` | Cumplido |
| R9 | `test_detection_splits_late_and_never`; tablas del notebook | Cumplido |
| R10 | `test_gate_needs_the_three_conditions` (A5), `test_four_points_keep_the_rule` (A12) | Cumplido. La segunda puerta no se superó |
| R11 | No se creó la página; resultado publicado en el notebook y el README | Cumplido |
| R12 a R21 y R23 | Página y simulador (A6, A7, A8 y A10) | No se hacen, por R11 |
| R22 | `test_same_seed_same_scores` y dos ejecuciones idénticas de `reserve` (A9) | Cumplido |
| R24 | [README](../../README.md) y [06_delay_risk](../../notebooks/06_delay_risk.ipynb) | Cumplido |

**Los fallos por tipo en los meses reservados (R9).** La regla elegida detecta el 22,5 % de los que llegaron tarde (la de
la compra, el 24,4 %) y el 33,8 % de los que nunca llegaron (19,1 %). Toda la mejora está en el segundo grupo, donde la
fecha de despacho falta a menudo.
