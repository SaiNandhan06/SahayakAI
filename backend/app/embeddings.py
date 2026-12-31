"""Local sentence embeddings (ONNX, CPU). Returns None when the model cannot be loaded."""

import logging
import os
import threading
import warnings

import numpy as np

from app.config import settings

logger = logging.getLogger("sahayak.embeddings")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

_model = None
_failed = False
_lock = threading.Lock()


def _load():
    global _model, _failed
    if not settings.embeddings_enabled or _failed:
        return None
    with _lock:
        if _model is None and not _failed:
            try:
                from fastembed import TextEmbedding

                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    _model = TextEmbedding(settings.embedding_model, cache_dir=settings.embedding_cache)
            except Exception:
                _failed = True
                logger.exception("Embedding model unavailable. Falling back to keyword-only mode.")
    return _model


def available() -> bool:
    return _load() is not None


def embed(texts: list[str]) -> np.ndarray | None:
    model = _load()
    if model is None:
        return None
    return np.asarray(list(model.embed(texts)), dtype=np.float32)


def embed_query(text: str) -> np.ndarray | None:
    model = _load()
    if model is None:
        return None
    return np.asarray(next(iter(model.query_embed(text))), dtype=np.float32)
