"""Pedidos inventados para las pruebas del riesgo de retraso."""

import numpy as np
import pandas as pd

from src.risk.orders import label_orders


def days(n) -> pd.TimedeltaIndex:
    return pd.to_timedelta(n, unit="D")


def fake_orders(n: int = 3000, start: str = "2017-01-01", length: int = 300, seed: int = 0) -> pd.DataFrame:
    """Los pedidos lejanos fallan mucho más: es la señal que un modelo debe encontrar."""
    rng = np.random.default_rng(seed)
    distance = rng.uniform(10, 3000, n)
    fails = rng.random(n) < np.where(distance > 2400, 0.5, 0.02)
    day = pd.Series(pd.Timestamp(start) + days(rng.integers(0, length, n)))
    promised = day + days(rng.integers(10, 30, n))
    sent = day + days(rng.integers(1, 12, n))
    arrived = pd.Series(np.where(fails, promised + days(rng.integers(8, 20, n)), sent + days(rng.integers(1, 5, n))))
    never = fails & (rng.random(n) < 0.3)
    df = pd.DataFrame({
        "order_id": [f"o{i:05d}" for i in range(n)], "status": np.where(never, "shipped", "delivered"),
        "dia": day, "prometida": promised, "transportista": sent, "entregada": arrived.mask(never),
        "limite_envio": day + days(6), "seller_id": rng.choice([f"s{i}" for i in range(20)], n), "estado": rng.choice(["SP", "RJ", "BA"], n),
        "estado_vendedor": rng.choice(["SP", "PR"], n), "categoria": rng.choice(["toys", "books", None], n),
        "precio": rng.uniform(10, 300, n), "flete": rng.uniform(5, 50, n), "productos": 1,
        "peso": rng.uniform(100, 5000, n), "volumen": rng.uniform(500, 9000, n), "distancia": distance,
    })
    return label_orders(df.sort_values(["dia", "order_id"]))
