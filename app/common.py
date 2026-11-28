"""Общие настройки и модель эмбеддингов."""
import os
from functools import lru_cache

PG_DSN = os.getenv("PG_DSN", "postgresql://rag:rag@localhost:5433/rag")
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"  # 384 измерения


@lru_cache(maxsize=1)
def model():
    from fastembed import TextEmbedding
    return TextEmbedding(model_name=MODEL_NAME, cache_dir="/models")


def embed(texts):
    """Список текстов -> список векторов в текстовом формате pgvector."""
    return ["[" + ",".join(f"{x:.6f}" for x in v) + "]" for v in model().embed(texts)]
