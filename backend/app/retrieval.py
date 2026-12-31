"""
Hybrid search over the knowledge base.

BM25 finds exact words (app names, "CIBIL"); embeddings find meaning ("rainy day money").
Reciprocal Rank Fusion merges the two rankings. With ~30 documents an in-memory matrix is
faster and simpler than a vector database.
"""

import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np

from app import embeddings
from app.config import settings

DOCS_PATH = Path(__file__).parent / "knowledge" / "documents.json"
RRF_K = 20
_STOP = set("a an and are as at be by can do does for from how i in is it me my of on or should that the this to "
            "what when which will with you your am was have has much many about tell explain give show if".split())


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+(?:/[0-9]+)*", text.lower())
    stems = (re.sub(r"(ies)$", "y", w) if w.endswith("ies") else re.sub(r"(ing|ed|s)$", "", w) if len(w) > 4 else w for w in words)
    return [s for s, w in zip(stems, words) if w not in _STOP]


class KnowledgeBase:
    def __init__(self, docs: list[dict]):
        self.docs = docs
        # The title says what a document is about, so its words count three times.
        self.tokens = [Counter(tokenize(f"{d['title']} " * 3 + d["text"])) for d in docs]
        self.lengths = [sum(t.values()) for t in self.tokens]
        self.avg_length = sum(self.lengths) / len(docs)
        self.doc_freq = Counter(word for t in self.tokens for word in t)
        self.vectors = embeddings.embed([f"{d['title']}. {d['text']}" for d in docs])

    def bm25(self, query: str, k1: float = 1.4, b: float = 0.6) -> list[float]:
        scores = [0.0] * len(self.docs)
        for word in tokenize(query):
            df = self.doc_freq.get(word)
            if not df:
                continue
            idf = math.log(1 + (len(self.docs) - df + 0.5) / (df + 0.5))
            for i, counts in enumerate(self.tokens):
                tf = counts.get(word, 0)
                if tf:
                    scores[i] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * self.lengths[i] / self.avg_length))
        return scores

    def dense(self, query: str) -> list[float] | None:
        vector = embeddings.embed_query(query) if self.vectors is not None else None
        return None if vector is None else (self.vectors @ vector).tolist()

    def search(self, query: str, k: int | None = None, mode: str = "hybrid") -> list[dict]:
        k = k or settings.retriever_k
        sparse = self.bm25(query) if mode != "dense" else None
        dense = self.dense(query) if mode != "bm25" else None
        fused: dict[int, float] = {}
        for scores, floor in ((sparse, 1e-9), (dense, 0.0)):
            if scores is None:
                continue
            order = [int(i) for i in np.argsort(scores)[::-1] if scores[int(i)] > floor]
            for rank, i in enumerate(order):
                fused[i] = fused.get(i, 0) + 1 / (RRF_K + rank + 1)
        best = sorted(fused, key=lambda i: -fused[i])[:k]
        return [{**self.docs[i], "score": round(fused[i], 4)} for i in best]


@lru_cache(maxsize=1)
def knowledge_base() -> KnowledgeBase:
    return KnowledgeBase(json.loads(DOCS_PATH.read_text(encoding="utf-8")))
