"""Quality gates: these fail if a change makes the model or search clearly worse."""

import json

from app import classifier
from app.categories import MODEL_CATEGORIES
from app.textnorm import clean_merchant
from evals.retrieval_eval import evaluate
from ml.dataset import CHALLENGE, KNOWN, parse


def test_no_merchant_is_in_both_training_and_challenge():
    assert not {n for n, _ in parse(KNOWN)} & {n for n, _ in parse(CHALLENGE)}
    assert set(KNOWN) == set(CHALLENGE) == set(MODEL_CATEGORIES)


def test_well_known_merchants():
    names = {"SWIGGY": "Food & Dining", "PAYTM*UBER INDIA": "Travel", "netflix@ybl": "Entertainment", "BESCOM": "Bills & Utilities",
             "APOLLO PHARMACY 1123": "Health", "BIGBASKET": "Groceries", "Rahul Sharma": "Transfers"}
    assert [p.category for p in classifier.predict_many(list(names))] == list(names.values())


def test_accuracy_on_unseen_merchants():
    pairs = parse(CHALLENGE)
    predictions = classifier.predict_many([n for n, _ in pairs])
    right = [p.category == c for p, (_, c) in zip(predictions, pairs)]
    accepted = [ok for ok, p in zip(right, predictions) if not p.needs_review]
    assert sum(right) / len(right) >= 0.75
    assert sum(accepted) / len(accepted) >= 0.90


def test_unknown_text_asks_for_review():
    for name in ("", "???", "Green Leaf Enterprises"):
        assert classifier.predict(name).needs_review


def test_cleaning():
    assert clean_merchant("RAZORPAY*SWIGGY 8812") == "swiggy"
    assert clean_merchant("chaayos@okaxis") == "chaayos"
    assert clean_merchant("INDIA") == "india"


def test_search_quality():
    report = evaluate()
    assert report["hybrid"]["hit_at_4"] >= 0.9
    assert report["hybrid"]["mrr"] >= max(report["bm25"]["mrr"], report["dense"]["mrr"])


def test_works_without_embeddings(monkeypatch):
    monkeypatch.setattr("app.embeddings._load", lambda: None)
    assert classifier.predict("SWIGGY").category == "Food & Dining"


def test_saved_metrics_match_the_dataset():
    metrics = json.loads(classifier.MODEL_PATH.with_name("metrics.json").read_text())
    assert metrics["merchants"] == {"known": len(parse(KNOWN)), "challenge": len(parse(CHALLENGE))}
