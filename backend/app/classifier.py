"""
Merchant category classifier (serving side).

Averages two models: TF-IDF character patterns and sentence embeddings. If embeddings are
unavailable it uses TF-IDF alone. Low-confidence predictions are flagged for review.
Train it with:  python -m ml.train
"""

import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

from app import embeddings
from app.categories import OTHER
from app.textnorm import clean_merchant

logger = logging.getLogger("sahayak.classifier")
MODEL_PATH = Path(__file__).resolve().parent.parent / "ml" / "artifacts" / "classifier.joblib"


@dataclass(frozen=True)
class Prediction:
    category: str
    confidence: float
    needs_review: bool


@lru_cache(maxsize=1)
def _bundle() -> dict | None:
    # joblib files can run code when loaded: only ever load the artifact built by ml/train.py.
    try:
        return joblib.load(MODEL_PATH)
    except Exception:
        logger.exception("Classifier not found. Run: python -m ml.train")
        return None


def predict_many(merchants: list[str]) -> list[Prediction]:
    cleaned = [clean_merchant(m) for m in merchants]
    bundle = _bundle()
    if bundle is None or not cleaned:
        return [Prediction(OTHER, 0.0, True) for _ in cleaned]

    probs = bundle["tfidf"].predict_proba(cleaned)
    threshold = bundle["threshold_tfidf"]
    vectors = embeddings.embed(cleaned)
    if vectors is not None:
        probs = (probs + bundle["embedding"].predict_proba(vectors)) / 2
        threshold = bundle["threshold"]

    results = []
    for text, row in zip(cleaned, probs):
        if not text:
            results.append(Prediction(OTHER, 0.0, True))
            continue
        best = int(np.argmax(row))
        confidence = float(row[best])
        results.append(Prediction(str(bundle["classes"][best]), round(confidence, 3), confidence < threshold))
    return results


def predict(merchant: str) -> Prediction:
    return predict_many([merchant])[0]
