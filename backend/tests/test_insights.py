from datetime import date

from app import insights
from app.privacy import redact


def txn(day, rupees, merchant="SWIGGY", category="Food & Dining", direction="debit", id=1):
    return {"id": id, "txn_date": day, "amount_paise": rupees * 100, "merchant": merchant, "merchant_key": merchant.lower(),
            "category": category, "direction": direction, "needs_review": False}


def test_indian_number_format():
    assert insights.inr(123456700) == "₹12,34,567"
    assert insights.inr(99900) == "₹999"
    assert insights.inr(0) == "₹0"


def test_investments_and_transfers_are_not_spending():
    rows = [txn("2026-02-01", 100), txn("2026-02-02", 5000, "GROWW", "Investments"), txn("2026-02-03", 900, "Rahul", "Transfers")]
    assert insights.by_category(rows, "2026-02") == {"Food & Dining": 10000}


def test_budget_status():
    rows = [txn("2026-02-10", 900)]
    status = lambda limit, day: insights.budget_status(rows, {"Food & Dining": limit * 100}, "2026-02", date(2026, 2, day))[0]["status"]
    assert status(800, 14) == "over"
    assert status(1000, 14) == "at_risk"      # 90% used
    assert status(1500, 14) == "at_risk"      # on pace for 1,800
    assert status(2000, 14) == "ok"
    assert status(1500, 28) == "ok"


def test_recurring_bill_is_found_and_dated():
    rows = [txn(f"2026-0{m}-04", 649, "NETFLIX", "Entertainment") for m in (1, 2, 3)]
    [bill] = insights.recurring_bills(rows, date(2026, 3, 20))
    assert (bill["next_date"], bill["amount"], bill["confidence"], bill["days_away"]) == ("2026-04-04", 649, "high", 15)


def test_irregular_or_cancelled_payments_are_not_bills():
    assert insights.recurring_bills([txn("2026-01-04", 100), txn("2026-01-09", 100)], date(2026, 1, 20)) == []
    assert insights.recurring_bills([txn("2026-01-04", 100), txn("2026-02-04", 300)], date(2026, 2, 20)) == []
    assert insights.recurring_bills([txn("2026-01-04", 100), txn("2026-02-04", 100)], date(2026, 6, 1)) == []


def test_month_end_dates():
    assert insights._add_month(date(2026, 1, 31)) == date(2026, 2, 28)
    assert insights._add_month(date(2026, 12, 31)) == date(2027, 1, 31)
    assert insights.previous_month("2026-01") == "2025-12"


def test_overview_with_no_data():
    result = insights.overview([], {}, date(2026, 2, 5))
    assert result["spent"] == 0 and result["categories"] == [] and result["month"] == "2026-02"


def test_new_month_opens_on_the_last_full_month():
    rows = [txn("2026-01-10", 100), txn("2026-02-01", 50)]
    assert insights.overview(rows, {}, date(2026, 2, 2))["month"] == "2026-01"
    assert insights.overview(rows, {}, date(2026, 2, 6))["month"] == "2026-02"


def test_redaction():
    text = redact("Call 9876543210, PAN ABCDE1234F, card 4111 1111 1111 1111, mail a.b@x.com, pay x@ybl, OTP is 482913, spent Rs.12,340 on 21-Feb-26")
    for secret in ("9876543210", "ABCDE1234F", "4111", "a.b@x.com", "x@ybl", "482913"):
        assert secret not in text
    assert "Rs.12,340 on 21-Feb-26" in text
