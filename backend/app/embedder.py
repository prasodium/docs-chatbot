"""Local text embeddings with fastembed (ONNX, CPU). Loaded once, on first use."""
import threading

from app import config

_model = None
_lock = threading.Lock()


def _get_model():
    global _model
    with _lock:
        if _model is None:
            from fastembed import TextEmbedding
            config.MODEL_DIR.mkdir(parents=True, exist_ok=True)
            _model = TextEmbedding(config.EMBED_MODEL, cache_dir=str(config.MODEL_DIR))
        return _model


def embed_documents(texts: list[str]) -> list[list[float]]:
    return [v.tolist() for v in _get_model().passage_embed(texts)]


def embed_queries(texts: list[str]) -> list[list[float]]:
    """bge models get their query instruction prefix added by fastembed."""
    return [v.tolist() for v in _get_model().query_embed(texts)]
