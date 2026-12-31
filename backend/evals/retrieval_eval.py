"""Measure search quality.   Run from backend/:  python -m evals.retrieval_eval"""

import json
from pathlib import Path

from app.retrieval import knowledge_base

# (question, acceptable document ids). Worded the way people ask, not the way the documents are written.
CASES = [
    ("Which bucket does my Starbucks latte go in?", {"cat-food"}),
    ("is blinkit food or groceries", {"cat-groceries"}),
    ("where do petrol and fastag go", {"cat-travel"}),
    ("is my house rent a utility", {"cat-bills"}),
    ("I keep buying stuff online on impulse", {"cat-shopping"}),
    ("gym membership category", {"cat-health"}),
    ("too many OTT subscriptions", {"cat-entertainment"}),
    ("why is my SIP not in my total spending", {"cat-investments-transfers"}),
    ("money I sent to a friend is missing from expenses", {"cat-investments-transfers"}),
    ("which bank SMS formats can you read", {"sms-parsing"}),
    ("do you save the full text of my messages", {"sms-parsing", "privacy"}),
    ("the category is wrong, how do I fix it", {"sms-category-model"}),
    ("how do overspend alerts work", {"feature-overspend"}),
    ("will you warn me before I cross my limit", {"feature-overspend"}),
    ("how do you know when my next bill is", {"feature-recurring"}),
    ("is my personal information shared with the AI", {"privacy"}),
    ("explain the 50/30/20 rule", {"budget-503020"}),
    ("how should I split my salary", {"budget-503020"}),
    ("my income changes every month, I freelance", {"budget-zero-based", "save-emergency"}),
    ("does daily chai really matter", {"budget-small-expenses"}),
    ("I order in too often, help", {"budget-cut-food"}),
    ("reduce swiggy and zomato bills", {"budget-cut-food"}),
    ("I never have anything left to save at month end", {"budget-pay-yourself"}),
    ("how big should my rainy day money be", {"save-emergency"}),
    ("what if I lose my job", {"save-emergency"}),
    ("what is a sip", {"save-sip"}),
    ("rupee cost averaging", {"save-sip"}),
    ("is my bank deposit safe if the bank fails", {"save-fd-rd"}),
    ("can I just pay the minimum due", {"debt-credit-card"}),
    ("how to improve my cibil", {"debt-cibil"}),
    ("does checking my score lower it", {"debt-cibil"}),
    ("which loan should I clear first", {"debt-payoff"}),
    ("someone asked me to scan a QR to get a refund", {"safety-upi"}),
    ("I got scammed, who do I call", {"safety-fraud-report"}),
    ("money was stolen from my account", {"safety-fraud-report"}),
    ("what is the CRED app", {"app-cred"}),
    ("best place for a beginner to buy mutual funds", {"app-groww", "apps-for-saving"}),
    ("app that rounds up my payments", {"app-jar"}),
    ("phonepe or google pay", {"app-paytm-phonepe"}),
    ("what apps help me save money", {"apps-for-saving"}),
]


def evaluate() -> dict:
    kb = knowledge_base()
    results = {}
    for mode in ("bm25", "dense", "hybrid"):
        ranks = []
        for question, wanted in CASES:
            found = [d["id"] for d in kb.search(question, k=10, mode=mode)]
            ranks.append(next((i + 1 for i, doc in enumerate(found) if doc in wanted), None))
        n = len(CASES)
        results[mode] = {
            "hit_at_1": round(sum(r == 1 for r in ranks) / n, 3),
            "hit_at_4": round(sum(r is not None and r <= 4 for r in ranks) / n, 3),
            "mrr": round(sum(1 / r for r in ranks if r) / n, 3),
        }
        if mode == "hybrid":
            results["misses"] = [q for (q, _), r in zip(CASES, ranks) if r is None or r > 4]
    return {"questions": len(CASES), "documents": len(kb.docs), **results}


if __name__ == "__main__":
    report = evaluate()
    path = Path(__file__).parent / "retrieval_report.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
