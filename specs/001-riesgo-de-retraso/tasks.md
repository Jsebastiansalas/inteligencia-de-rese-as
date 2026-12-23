# Tareas 001: pedidos en riesgo de retraso

Cada tarea sigue el mismo ciclo: escribir la prueba, verla fallar, programar lo mínimo, verla pasar, correr
`ruff check .` y todas las pruebas, y hacer un commit local. Diseño y motivos en [plan.md](plan.md).

Para correr una prueba: `uv run --all-extras pytest tests/test_risk_orders.py -v`

## Fase 1: ¿sirve el modelo?

### [x] Tarea 1: coordenadas en la base

- **Cambia:** `src/config.py` (`OLIST_FILES["geolocation"]`), `tests/test_load.py` (CSV falso)
- **Prueba:** `test_load_creates_tables_and_enriched_view` exige `counts["geolocation"] == 1`
- **Después:** `uv run python -m src.data.load` y comprobar que `reviews_enriched` conserva sus filas

### [x] Tarea 2: pedidos y fallo (R1, A1)

- **Crea:** `src/risk/__init__.py`, `src/risk/orders.py`, `tests/test_risk_orders.py`
- **Ofrece:**
  - `label_orders(df: pd.DataFrame) -> pd.DataFrame`: filtra y agrega `limite`, `llego`, `fallo`
  - `load_orders(db_path: Path = DB_PATH) -> pd.DataFrame`: columnas `order_id, dia, prometida, transportista, entregada,
    seller_id, estado, estado_vendedor, categoria, precio, flete, productos, peso, volumen, distancia` y las tres anteriores
- **Pruebas:**
  - `test_failure_starts_on_the_eighth_day`: 7 días tarde es `False`; 8 días y sin entregar son `True`
  - `test_excluded_orders`: no quedan cancelados, no disponibles, entregados sin fecha ni pedidos sin productos
  - `test_first_seller_counts`: con dos vendedores, usa el del producto 1 y suma los precios de ambos
- **Comprobación con datos reales:** 98.191 pedidos, 2.862 tarde y 1.721 nunca entregados

### [x] Tarea 3: variables sin mirar al futuro (R2, R3, A2)

- **Crea:** `src/risk/features.py`, `tests/test_risk_features.py`
- **Usa:** la tabla de `load_orders`
- **Ofrece:**
  - `failure_rate(orders, keys: list[str], days: int = 90, weight: int = 50) -> pd.Series`
  - `build_features(orders: pd.DataFrame) -> pd.DataFrame`: mismo índice; constantes `NUMERIC`, `CATEGORICAL`
- **Pruebas:**
  - `test_future_does_not_change_features` (A2): para varios pedidos, cambiar entregas y pedidos desde su día en
    adelante deja sus variables idénticas
  - `test_yesterday_does_change_features`: cambiar una entrega conocida ayer sí las cambia. Sin esta, la anterior
    pasaría con un historial vacío
  - `test_result_counts_only_after_its_limit`: un éxito entregado pronto no cuenta hasta su `limite`
  - `test_new_seller_gets_national_rate`

### [x] Tarea 4: simulación mes a mes (R4, R5, R7, A3)

- **Crea:** `src/risk/backtest.py`, `tests/test_risk_backtest.py`
- **Ofrece:**
  - `training_rows(orders, month: pd.Timestamp) -> pd.Series` (máscara)
  - `RULES: dict[str, str]` (nombre y variable que la ordena) con `regla_estado`, `regla_ruta` y `regla_vendedor`
  - `make_model(name: str) -> Pipeline`, con `"logistica"` o `"arboles"`
  - `backtest(orders, features, months, model: str) -> pd.DataFrame`: columnas `order_id, dia, fallo, llego, modelo,
    regla_estado, regla_ruta, regla_vendedor` (las cuatro últimas son puntajes)
- **Pruebas:**
  - `test_training_ends_before_the_month` (A3): un `limite` del 28 de febrero entra en marzo; uno del 1 de marzo, no
  - `test_missing_weight_and_distance_still_get_a_score`, con ambos modelos
  - `test_model_learns_a_planted_signal`: con fallos ligados a la distancia, detecta más que el azar
  - `test_same_seed_same_scores` (parte de A9)

### [x] Tarea 5: medida y puerta (R8, R9, R10, A4, A5)

- **Crea:** `src/risk/evaluate.py`, `tests/test_risk_evaluate.py`
- **Ofrece:**
  - `attended(pred, score: str, percent: int) -> pd.Series` (máscara)
  - `detection(pred, scores: list[str], percent: int = 10) -> pd.DataFrame`: total y por mes, con azar, tarde y nunca
  - `difference_interval(pred, a: str, b: str, percent: int = 10, n: int = 2000) -> tuple[float, float]`
  - `gate(pred, rule: str) -> dict[str, bool]`: claves `cinco_puntos`, `intervalo`, `cuatro_meses`, `pasa`
- **Pruebas:**
  - `test_attended_rounds_up_each_day` (A4): 25 pedidos dan 3; 1 pedido da 1; 30 pedidos dan 3
  - `test_ties_do_not_depend_on_row_order`
  - `test_detection_splits_late_and_never` y `test_month_without_failures_is_empty_not_error`
  - `test_interval_of_identical_scores_is_zero`
  - `test_gate_needs_the_three_conditions` (A5): tres casos, cada uno incumple solo una

### [x] Tarea 6: elegir con los meses de desarrollo (R6, R7)

- **Crea:** `src/risk/run.py` (comando `develop`), `specs/001-riesgo-de-retraso/decisions.md`
- **Hace:** compara las tres reglas y los dos modelos de octubre de 2017 a febrero de 2018, y anota cada variante
- **Prueba:** `test_develop_never_reads_reserved_months`: el comando falla si recibe un mes de marzo a agosto de 2018
- **Resultado:** ningún modelo supera a la regla. Ver [decisions.md](decisions.md). De ahí sale la versión 2

## Fase 1B: revisar a los 7 días (versión 2)

### [x] Tarea 6B: estado del pedido a los 7 días (R2, R3, A2, A11)

- **Cambia:** `src/risk/orders.py`, `src/risk/features.py` y sus pruebas
- **Ofrece:**
  - `label_orders` agrega `revision`, `sin_despachar` y `entregado`; `load_orders`, además, `limite_envio`
  - `failure_rate`, `overdue_share` y las demás reciben `now: pd.Series`, el día de referencia
  - `build_features(orders) -> pd.DataFrame`, ahora a fecha de `revision`, con `sin_despachar`, `dias_vencidos`,
    `dias_despachado`, `cola_vendedor` y `margen` (los días que sobran). Incluye `fallos_ruta_compra`
- **Pruebas:**
  - `test_dispatched_on_review_day_is_not_known_yet` (A11)
  - `test_future_does_not_change_features` (A2), ahora desde el día de revisión
  - `test_purchase_rule_ignores_the_week_after`: cambiar esa semana no altera `fallos_ruta_compra`
  - `test_seller_queue_counts_only_undispatched_orders`
- **Comprobación con datos reales:** en desarrollo, 12,2 % sin despachar y 16,6 % ya entregados

### [x] Tarea 6C: reglas nuevas y puerta reutilizable (R5, R7, R8, R10, A4, A5, A12)

- **Cambia:** `src/risk/backtest.py`, `src/risk/evaluate.py` y sus pruebas
- **Ofrece:**
  - `rule_scores(orders, features) -> pd.DataFrame`: `regla_compra, regla_ruta, regla_vendedor, regla_plazo`
  - `gate(pred, a: str, b: str) -> dict[str, bool]`
- **Pruebas:**
  - `test_rules_put_undispatched_orders_first`
  - `test_overdue_rule_breaks_ties_with_the_route`
  - `test_delivered_orders_go_last` (A4), con las reglas y con ambos modelos
  - `test_gate_needs_the_three_conditions` (A5) se conserva; `test_four_points_keep_the_rule` (A12) se agrega

### [x] Tarea 6D: elegir el método (R6, R7, R10)

- **Cambia:** `src/risk/run.py` y `decisions.md`
- **Hace:** compara reglas y modelos con los meses de desarrollo y aplica la primera puerta
- **Termina cuando:** `METHOD` está escrito y guardado en un commit, con el motivo en `decisions.md`

### [x] Tarea 7: abrir los meses reservados (R6, R10, R11, R22, A9)

- **Agrega:** comando `reserve` en `src/risk/run.py`
- **Prueba:** `test_reserve_refuses_a_different_choice`: con otra huella guardada, termina con error y no escribe nada
- **Hace:** compara el método elegido con `regla_compra` en una ejecución, el resultado de la puerta en `decisions.md` y una segunda ejecución idéntica para A9

> **PAUSA.** Te enseño el resultado, sea cual sea. Si no pasa, se salta a la tarea 11.
>
> **Resultado:** no pasa. Ver [decisions.md](decisions.md). La fase 2 no se hace, salvo que cambie la especificación.

## Fase 2: página y simulador, solo si se supera la segunda puerta

> **No se hace.** La segunda puerta no se superó (R11).

### [ ] Tarea 8: cuentas del simulador (R18, R19, R20, A6, A7)

- **Crea:** `src/risk/costs.py`, `tests/test_risk_costs.py`
- **Ofrece:** `simulate(attended: float, late: float, never: float, cost: float, avoided: float, loss: float, effect:
  float) -> Outcome`, con `prevented, prevented_never, fewer_bad, spent, net, break_even: float | None`
- **Pruebas:**
  - `test_spec_example` (A6): `simulate(100, 20, 0, 5, 0.5, 100, 0.68)` da `spent == 500`, `fewer_bad == 6.8`,
    `net == 180` y `break_even == 73.53` al redondear
  - `test_nothing_prevented_has_no_break_even` (A7)
  - `test_never_delivered_are_counted_without_value`: cambian `prevented_never`, pero no `net`
  - `test_free_action_breaks_even_at_zero`

### [ ] Tarea 9: motivos y archivos publicados (R13, R15, R21, A8)

- **Crea:** comando `export` y `tests/test_risk_export.py`. `src/risk/reasons.py`, solo si gana un modelo
- **Ofrece:** los motivos de cada pedido, hasta tres frases con su dato
- **Pruebas:**
  - `test_reasons_match_the_order`: un pedido despachado nunca dice «sin despachar». Con un modelo, además, el primer
    motivo es la señal plantada
  - `test_published_files_have_no_identifiers` (A8): lista cerrada de columnas permitidas, sobre los archivos reales de
    `app/data`

### [ ] Tarea 10: página «Riesgo» (R12 a R17, R20, R21, R23, A7, A10)

- **Crea:** `app/views/risk.py`. **Cambia:** `app/dashboard.py`, `DESIGN.md` (nueve páginas), `tests/test_app.py`
- **Pruebas:**
  - `risk` se suma a `test_pages_load_without_errors`; en GitHub Actions corre sin `data/raw` (A10)
  - `test_risk_explains_when_nothing_is_prevented`: con 0 % evitado aparece el mensaje y no un número
  - `test_risk_says_it_is_a_simulation` y `test_example_costs_are_labelled`
- **Revisión visual:** 1300 px con las nueve páginas a la vista, móvil de 390 px, teclado, alto contraste y consola
  sin errores

### [x] Tarea 11: contarlo y cerrar (R9, R11, R24)

- **Crea:** `notebooks/06_delay_risk.ipynb`. **Cambia:** `README.md`
- **Hace:** publica el resultado, sea bueno o malo, con los límites de la sección 8 de la especificación
- **Cierra:** tabla en `decisions.md` con cada requisito, la prueba que lo demuestra y su resultado
