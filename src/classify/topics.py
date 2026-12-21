"""Descubre los temas de las quejas con BERTopic.

Uso:
    python -m src.classify.topics
"""

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer

from src.config import REVIEWS_CLEAN_PATH, SEED, TOPIC_SUMMARY_PATH, TOPICS_PATH
from src.features.embeddings import get_embeddings

MIN_TOPIC_SIZE = 60

# Olist reemplazó los nombres de las tiendas por casas de Juego de Tronos.
STORE_NAMES = ["stark", "lannister", "targaryen", "baratheon"]
# Palabras vacías para describir los temas. "nao" y "sem" se conservan: cambian el sentido.
COMMON_WORDS = (
    "a ao aos as ate com como da das de dele do dos e ela ele em entre era essa esse esta estao "
    "estava este eu foi for ha isso ja la lhe mais mas me mesmo meu meus minha muito na nas no nos "
    "num o os ou para pela pelo pois por pra porque qual quando que se ser seu so sou sua tambem "
    "te tem ter teve tive um uma vc vcs voces"
)
STOPWORDS = STORE_NAMES + COMMON_WORDS.split()


def load_complaints() -> pd.DataFrame:
    """Reseñas de 1 a 3 estrellas con texto."""
    df = pd.read_parquet(REVIEWS_CLEAN_PATH)
    return df[df["has_text"] & (df["review_score"] <= 3)].sort_values("review_id", ignore_index=True)


def fit_topics(texts: list[str], embeddings: np.ndarray):
    """Agrupa los textos. El tema -1 reúne los que no encajan en ningún grupo."""
    from bertopic import BERTopic  # importación lenta
    from hdbscan import HDBSCAN
    from umap import UMAP

    model = BERTopic(
        language="multilingual",  # con el valor por defecto borra las letras con tilde
        umap_model=UMAP(
            n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine", random_state=SEED
        ),
        hdbscan_model=HDBSCAN(min_cluster_size=MIN_TOPIC_SIZE, min_samples=10),
        vectorizer_model=CountVectorizer(
            ngram_range=(1, 2), stop_words=STOPWORDS, strip_accents="unicode", min_df=5
        ),
    )
    topics, _ = model.fit_transform(texts, embeddings)
    return model, np.asarray(topics)


def topic_summary(df: pd.DataFrame, model) -> pd.DataFrame:
    """Tamaño, palabras clave y contexto operativo de cada tema."""
    out = df.groupby("topic").agg(
        reseñas=("review_id", "size"),
        nota_media=("review_score", "mean"),
        pct_no_a_tiempo=("delay_group", lambda s: 100 * (s != "A tiempo").mean()),
    )
    out["palabras"] = [", ".join(w for w, _ in model.get_topic(t)[:8]) for t in out.index]
    return out.sort_values("reseñas", ascending=False)


def main() -> None:
    df = load_complaints()
    texts = df["text"].tolist()
    model, df["topic"] = fit_topics(texts, get_embeddings(texts))
    summary = topic_summary(df, model)
    TOPICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    df[["review_id", "topic"]].to_parquet(TOPICS_PATH, index=False)
    summary.to_csv(TOPIC_SUMMARY_PATH)

    print(f"{len(df):,} quejas · {(summary.index >= 0).sum()} temas")
    print(f"Sin tema claro: {(df['topic'] == -1).mean():.1%}\n")
    print(summary.round(1).to_string())


if __name__ == "__main__":
    main()
