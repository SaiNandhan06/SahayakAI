"""Messages in, saved transactions out: parse, categorise, de-duplicate, store."""

import calendar
import hashlib
import random
import re
from datetime import date, timedelta

from app import classifier, db
from app.categories import CASH, INCOME, NON_CONSUMPTION, OTHER
from app.clock import today
from app.sms_parser import MAX_MESSAGES, ParsedSms, parse_sms, split_messages
from app.textnorm import clean_merchant


def _fingerprint(session_id: str, raw: str) -> str:
    return hashlib.sha256(f"{session_id}|{re.sub(r'\s+', ' ', raw).lower()}".encode()).hexdigest()


def _key(p: ParsedSms) -> str:
    if p.merchant.startswith("Unknown"):  # unrelated payees must not share one learned category
        return "unknown:" + hashlib.sha256(p.raw.encode()).hexdigest()[:12]
    return clean_merchant(p.merchant) or p.merchant.lower()


def analyse(session_id: str, text: str) -> list[tuple[ParsedSms, dict | None]]:
    parsed = [parse_sms(m) for m in split_messages(text)[:MAX_MESSAGES]]
    overrides = db.get_overrides(session_id)
    to_predict = [p.merchant for p in parsed if p.ok and p.direction == "debit" and not p.is_cash]
    predictions = iter(classifier.predict_many(to_predict))

    results = []
    for p in parsed:
        if not p.ok:
            results.append((p, None))
            continue
        category, confidence, review = INCOME, 1.0, False
        if p.is_cash:
            category = CASH
        elif p.direction == "debit":
            prediction = next(predictions)
            category, confidence, review = prediction.category, prediction.confidence, prediction.needs_review
            if p.merchant == "Unknown payee":
                category, confidence, review = OTHER, 0.0, True
            elif review and category in NON_CONSUMPTION:
                category = OTHER  # an unsure guess must not hide a payment from the spending total
        if p.direction == "debit" and _key(p) in overrides:
            category, confidence, review = overrides[_key(p)], 1.0, False
        results.append((p, {
            "txn_date": p.txn_date.isoformat(), "amount_paise": p.amount_paise, "direction": p.direction,
            "merchant": p.merchant, "merchant_key": _key(p), "category": category, "confidence": confidence,
            "needs_review": int(review), "bank": p.bank, "account_last4": p.account_last4,
            "fingerprint": _fingerprint(session_id, p.raw),
        }))
    return results


def import_text(session_id: str, text: str) -> dict:
    results = analyse(session_id, text)
    rows = [row for _, row in results if row]
    added = db.add_transactions(session_id, rows)
    return {
        "added": added,
        "duplicates": len(rows) - added,
        "skipped": [{"text": p.raw[:120], "reason": p.reason} for p, row in results if row is None],
        "needs_review": sum(r["needs_review"] for r in rows),
        "rows": rows,
    }


# ── Sample data ─────────────────────────────────────────────────────────────

def sample_messages(end: date | None = None) -> str:
    """About four months of made-up messages that go through the same pipeline as real ones."""
    end = end or today()
    rng = random.Random(20)
    messages: list[tuple[date, str]] = []

    def debit(day: date, amount: float, merchant: str) -> None:
        ref = rng.randint(10**11, 10**12 - 1)
        style = rng.randrange(4)
        stamp = day.strftime("%d-%b-%y")
        body = [
            f"Your HDFC Bank Account XXXX1234 has been debited with INR {amount:,.2f} on {stamp}. Info: {merchant}. Available Bal: INR 48,210.50.",
            f"Dear customer, your A/c XX5678 is debited by Rs.{amount:.2f} on {day.strftime('%d%b%y')} trf to {merchant}. Ref {ref}. -SBI",
            f"ICICI Bank Acct XX901 debited for Rs {amount:.2f} on {stamp}; {merchant} credited. UPI:{ref}.",
            f"Rs.{amount:.2f} paid to {merchant} via Google Pay on {day.strftime('%d %b %Y')}. UPI Ref: {ref}.",
        ][style]
        messages.append((day, body))

    first = end.replace(day=1)
    months = [first]
    for _ in range(3):
        months.append((months[-1] - timedelta(days=1)).replace(day=1))

    for month in reversed(months):
        last_day = calendar.monthrange(month.year, month.month)[1]

        def on(day: int, month=month, last_day=last_day) -> date:
            return month.replace(day=min(day, last_day))

        messages.append((on(1), f"Rs.62,000.00 credited to your HDFC Bank A/c XXXX1234 on {on(1).strftime('%d-%b-%y')} by ACME TECH SALARY. Ref {rng.randint(10**8, 10**9)}."))
        debit(on(2), 15000, "House Rent")
        debit(on(4), 649, "NETFLIX")
        debit(on(6), 799, "JIO POSTPAID")
        debit(on(7), 5000, "GROWW SIP")
        debit(on(9), 1180, "ACT FIBERNET")
        debit(on(11), rng.randint(1450, 1600), "BESCOM")
        debit(on(12), 1200, "CULT FIT")
        for merchant, low, high, times in [
            ("SWIGGY", 180, 620, 5), ("ZOMATO", 220, 700, 4), ("CHAAYOS", 90, 260, 3), ("BIGBASKET", 600, 1900, 3),
            ("BLINKIT", 150, 640, 4), ("Raj Kirana Store", 80, 450, 3), ("UBER INDIA", 120, 480, 5), ("NAMMA METRO", 50, 200, 3),
            ("INDIAN OIL PETROL PUMP", 500, 1100, 2), ("AMAZON", 300, 2600, 2), ("MYNTRA", 700, 2400, 1),
            ("APOLLO PHARMACY", 150, 900, 1), ("BOOKMYSHOW", 350, 900, 1), ("Rahul Sharma", 200, 1500, 1),
            ("Green Leaf Enterprises", 200, 800, 1),
        ]:
            for _ in range(times + (3 if merchant in {"SWIGGY", "ZOMATO"} and month == months[1] else 0)):
                debit(on(rng.randint(1, last_day)), rng.randint(low, high), merchant)
        if month == months[1]:
            debit(on(18), 8999, "CROMA")
        messages.append((on(15), f"Rs.2000.00 withdrawn from ATM on {on(15).strftime('%d-%b-%y')} from A/c XX5678. Avl Bal Rs.21,400. -SBI"))

    return "\n\n".join(text for day, text in sorted(messages, key=lambda m: m[0]) if day <= end)


SAMPLE_BUDGETS = {"Food & Dining": 6000, "Groceries": 5000, "Travel": 4500, "Shopping": 5000, "Entertainment": 1500}
