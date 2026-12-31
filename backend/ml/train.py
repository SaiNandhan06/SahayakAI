"""
Train and evaluate the merchant classifier.   Run from backend/:  python -m ml.train

1. 5-fold cross-validation split BY MERCHANT, so a brand in a test fold was never trained on.
2. Out-of-fold predictions choose the review threshold.
3. The final model is trained on all KNOWN merchants and scored once on CHALLENGE merchants.
"""

import json
from datetime import date
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline, make_union

from app import embeddings
from app.categories import MODEL_CATEGORIES
from app.textnorm import clean_merchant
from ml.dataset import CHALLENGE, KNOWN, expand, parse

ARTIFACTS = Path(__file__).parent / "artifacts"
SEED = 7
TARGET_ACCURACY = 0.90  # wanted accuracy on predictions that skip review

KEYWORDS = {  # the simple baseline the model has to beat
    "Food & Dining": ["restaurant", "cafe", "pizza", "biryani", "food", "tiffin", "bakery", "coffee", "swiggy", "zomato"],
    "Groceries": ["kirana", "mart", "grocery", "provision", "milk", "vegetable", "basket"],
    "Travel": ["cab", "metro", "petrol", "fuel", "travels", "air", "irctc", "uber", "ola", "toll"],
    "Bills & Utilities": ["electricity", "gas", "recharge", "broadband", "bill", "rent", "insurance", "airtel", "jio"],
    "Shopping": ["amazon", "flipkart", "fashion", "store", "textiles", "jewellers", "electronics", "footwear"],
    "Health": ["hospital", "pharmacy", "medical", "clinic", "diagnostic", "fitness", "gym", "dental"],
    "Entertainment": ["cinema", "netflix", "movie", "games", "music", "tickets", "hotstar"],
    "Education": ["school", "college", "academy", "university", "course", "tuition", "institute"],
    "Investments": ["mutual fund", "securities", "broking", "gold", "deposit", "sip"],
}


def baseline(text: str) -> str:
    for category, words in KEYWORDS.items():
        if any(word in text for word in words):
            return category
    return "Transfers"


def new_tfidf():
    return make_pipeline(
        make_union(
            TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True),
            TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
        ),
        LogisticRegression(alpha=0.1, max_iter=2000, class_weight="balanced"),
    )


def new_embedding():
    return LogisticRegression(alpha=0.1, max_iter=3000, class_weight="balanced")


def prepare(pairs, copies, seed):
    texts, labels = expand(pairs, copies, seed)
    rows = sorted({(clean_merchant(t), y) for t, y in zip(texts, labels) if clean_merchant(t)})
    return [r[0] for r in rows], np.array([r[1] for r in rows])


def scores(y, predicted) -> dict:
    return {
        "accuracy": round(float(accuracy_score(y, predicted)), 3),
        "macro_f1": round(float(f1_score(y, predicted, average="macro")), 3),
    }


def pick_threshold(y, probs, classes) -> float:
    """Lowest confidence cut-off whose accepted predictions reach the target accuracy."""
    confidence, correct = probs.max(axis=1), classes[probs.argmax(axis=1)] == y
    for cut in np.arange(0.2, 0.95, 0.01):
        kept = confidence >= cut
        if kept.sum() >= 30 and correct[kept].mean() >= TARGET_ACCURACY:
            return round(float(cut), 2)
    return 0.9


def with_threshold(y, probs, classes, cut) -> dict:
    kept = probs.max(axis=1) >= cut
    correct = classes[probs.argmax(axis=1)] == y
    return {
        "auto_accepted": round(float(kept.mean()), 3),
        "accuracy_when_accepted": round(float(correct[kept].mean()), 3) if kept.any() else None,
    }


def main() -> None:
    if not embeddings.available():
        raise SystemExit("The embedding model is needed for training. Check your internet connection.")

    known, challenge = parse(KNOWN), parse(CHALLENGE)
    if {n for n, _ in known} & {n for n, _ in challenge}:
        raise SystemExit("Leak: a merchant is in both KNOWN and CHALLENGE.")

    X, y = prepare(known, 6, SEED)
    X_final, y_final = prepare(challenge, 3, SEED + 1)
    vectors = dict(zip(X, embeddings.embed(X)))

    def stack(texts):
        return np.stack([vectors[t] for t in texts])

    # Cross-validation, grouped by merchant.
    oof_y, oof_t, oof_e, folds = [], [], [], {"tfidf": [], "embedding": [], "blend": [], "keywords": []}
    known_labels = [c for _, c in known]
    splitter = StratifiedKFold(5, shuffle=True, random_state=SEED)
    for fold, (train_idx, test_idx) in enumerate(splitter.split(known, known_labels)):
        Xa, ya = prepare([known[i] for i in train_idx], 6, SEED)
        Xb, yb = prepare([known[i] for i in test_idx], 3, SEED + fold)
        missing = [t for t in {*Xa, *Xb} if t not in vectors]
        if missing:
            vectors.update(zip(missing, embeddings.embed(missing)))
        tfidf, emb = new_tfidf().fit(Xa, ya), new_embedding().fit(stack(Xa), ya)
        classes = tfidf.classes_
        pt, pe = tfidf.predict_proba(Xb), emb.predict_proba(stack(Xb))
        folds["tfidf"].append(scores(yb, classes[pt.argmax(1)]))
        folds["embedding"].append(scores(yb, classes[pe.argmax(1)]))
        folds["blend"].append(scores(yb, classes[((pt + pe) / 2).argmax(1)]))
        folds["keywords"].append(scores(yb, [baseline(t) for t in Xb]))
        oof_y.append(yb), oof_t.append(pt), oof_e.append(pe)

    oof_y, oof_t, oof_e = np.concatenate(oof_y), np.concatenate(oof_t), np.concatenate(oof_e)
    threshold = pick_threshold(oof_y, (oof_t + oof_e) / 2, classes)
    threshold_tfidf = pick_threshold(oof_y, oof_t, classes)

    # Final model, scored once on merchants it has never seen.
    tfidf, emb = new_tfidf().fit(X, y), new_embedding().fit(stack(X), y)
    pt, pe = tfidf.predict_proba(X_final), emb.predict_proba(embeddings.embed(X_final))
    blend = (pt + pe) / 2
    predicted = classes[blend.argmax(1)]

    ARTIFACTS.mkdir(exist_ok=True)
    joblib.dump(
        {"tfidf": tfidf, "embedding": emb, "classes": classes,
         "threshold": threshold, "threshold_tfidf": threshold_tfidf},
        ARTIFACTS / "classifier.joblib", compress=3,
    )
    metrics = {
        "trained_on": date.today().isoformat(),
        "merchants": {"known": len(known), "challenge": len(challenge)},
        "samples": {"train": len(X), "challenge": len(X_final)},
        "threshold": threshold,
        "cross_validation": {
            name: {k: round(float(np.mean([f[k] for f in rows])), 3) for k in ("accuracy", "macro_f1")}
            for name, rows in folds.items()
        },
        "challenge": {
            "keywords": scores(y_final, [baseline(t) for t in X_final]),
            "tfidf": scores(y_final, classes[pt.argmax(1)]),
            "embedding": scores(y_final, classes[pe.argmax(1)]),
            "blend": scores(y_final, predicted),
            "with_threshold": with_threshold(y_final, blend, classes, threshold),
        },
        "confusion": {
            "labels": MODEL_CATEGORIES,
            "matrix": confusion_matrix(y_final, predicted, labels=MODEL_CATEGORIES).tolist(),
        },
    }
    (ARTIFACTS / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in metrics.items() if k != "confusion"}, indent=2))


if __name__ == "__main__":
    main()
