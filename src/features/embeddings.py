"""Convierte textos en vectores (embeddings) y los guarda en disco para no recalcularlos."""

import hashlib
from pathlib import Path

import numpy as np

from src.config import EMBEDDING_MODEL, INTERIM_DIR


def cache_key(texts: list[str], model_name: str) -> str:
    """Cambia si cambian el modelo, los textos o su orden."""
    digest = hashlib.sha256(model_name.encode())
    for text in texts:
        digest.update(b"\x00" + text.encode())
    return digest.hexdigest()[:16]


def encode(texts: list[str], model_name: str) -> np.ndarray:
    from sentence_transformers import SentenceTransformer  # importación lenta

    model = SentenceTransformer(model_name)
    return model.encode(texts, batch_size=128, normalize_embeddings=True, show_progress_bar=False)


def get_embeddings(
    texts: list[str],
    model_name: str = EMBEDDING_MODEL,
    cache_dir: Path = INTERIM_DIR,
    encoder=encode,
) -> np.ndarray:
    """Un vector por texto, en el mismo orden."""
    path = cache_dir / f"embeddings_{cache_key(texts, model_name)}.npy"
    if path.exists():
        return np.load(path)
    vectors = np.asarray(encoder(texts, model_name))
    cache_dir.mkdir(parents=True, exist_ok=True)
    np.save(path, vectors)
    return vectors
