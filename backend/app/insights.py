"""Spending maths: totals, budgets, recurring bills and unusual payments. Pure functions, no LLM."""

import calendar
from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from app.categories import INCOME, NON_CONSUMPTION


def rupees(paise: int | float) -> float:
    return round(paise / 100, 2)


def inr(paise: int | float) -> str:
    """Indian digit grouping: 1234567 -> ₹12,34,567."""
    whole = f"{abs(round(paise / 100))}"
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ("-" if paise < 0 else "") + "₹" + ",".join([*groups, tail])


def month_key(day: date) -> str:
    return day.strftime("%Y-%m")


def previous_month(month: str) -> str:
    return month_key(date.fromisoformat(f"{month}-01") - timedelta(days=1))


def _spending(txns: list[dict], month: str) -> list[dict]:
    """Money actually consumed: excludes income, investments and transfers to people."""
    return [t for t in txns if t["txn_date"].startswith(month) and t["direction"] == "debit"
            and t["category"] not in NON_CONSUMPTION]


def _total(rows: list[dict]) -> int:
    return sum(r["amount_paise"] for r in rows)


def by_category(txns: list[dict], month: str) -> dict[str, int]:
    totals: dict[str, int] = defaultdict(int)
    for t in _spending(txns, month):
        totals[t["category"]] += t["amount_paise"]
    return dict(sorted(totals.items(), key=lambda kv: -kv[1]))


def _days_elapsed(month: str, today: date) -> tuple[int, int]:
    first = date.fromisoformat(f"{month}-01")
    length = calendar.monthrange(first.year, first.month)[1]
    return (min(today.day, length) if month_key(today) == month else length), length


def cumulative(txns: list[dict], month: str, today: date) -> list[float]:
    days, _ = _days_elapsed(month, today)
    daily: dict[int, int] = defaultdict(int)
    for t in _spending(txns, month):
        daily[int(t["txn_date"][8:10])] += t["amount_paise"]
    running, series = 0, []
    for day in range(1, days + 1):
        running += daily[day]
        series.append(rupees(running))
    return series


def budget_status(txns: list[dict], budgets: dict[str, int], month: str, today: date) -> list[dict]:
    totals = by_category(txns, month)
    elapsed, length = _days_elapsed(month, today)
    rows = []
    for category, limit in budgets.items():
        spent = totals.get(category, 0)
        projected = round(spent / elapsed * length)
        if spent > limit:
            status = "over"
        elif spent >= 0.85 * limit or (elapsed >= 7 and projected > limit):
            status = "at_risk"
        else:
            status = "ok"
        rows.append({"category": category, "limit": rupees(limit), "spent": rupees(spent), "remaining": rupees(limit - spent),
                     "percent": round(100 * spent / limit), "projected": rupees(projected), "status": status})
    return sorted(rows, key=lambda r: -r["percent"])


def _add_month(day: date) -> date:
    year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def recurring_bills(txns: list[dict], today: date) -> list[dict]:
    """A payee charged about once a month (26-35 days apart) for a similar amount (within 15%)."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for t in txns:
        if t["direction"] == "debit" and t["category"] != "Cash" and not t["merchant_key"].startswith("unknown:"):
            groups[t["merchant_key"]].append(t)

    bills = []
    for rows in groups.values():
        rows.sort(key=lambda t: t["txn_date"])
        if len(rows) < 2:
            continue
        dates = [date.fromisoformat(t["txn_date"]) for t in rows]
        typical = median(t["amount_paise"] for t in rows)
        gaps = [(b - a).days for a, b in zip(dates, dates[1:])]
        if not all(26 <= g <= 35 for g in gaps):
            continue
        if any(abs(t["amount_paise"] - typical) > 0.15 * typical for t in rows):
            continue
        due = _add_month(dates[-1])
        if (today - due).days > 7:  # probably cancelled
            continue
        bills.append({"merchant": rows[-1]["merchant"], "category": rows[-1]["category"], "amount": rupees(typical),
                      "next_date": due.isoformat(), "days_away": (due - today).days, "times_seen": len(rows),
                      "confidence": "high" if len(rows) >= 3 else "medium"})
    return sorted(bills, key=lambda b: b["next_date"])


def unusual_payments(txns: list[dict], month: str) -> list[dict]:
    """Payments over 3x the usual amount in their category, once there is enough history to compare."""
    amounts: dict[str, list[int]] = defaultdict(list)
    for t in txns:
        if t["direction"] == "debit":
            amounts[t["category"]].append(t["amount_paise"])
    flagged = []
    for t in _spending(txns, month):
        history = amounts[t["category"]]
        usual = median(history)
        if len(history) >= 5 and t["amount_paise"] > 3 * usual and t["amount_paise"] >= 200_000:
            flagged.append({"id": t["id"], "merchant": t["merchant"], "date": t["txn_date"], "category": t["category"],
                            "amount": rupees(t["amount_paise"]), "times_usual": round(t["amount_paise"] / usual, 1)})
    recurring = {b["merchant"] for b in recurring_bills(txns, date.fromisoformat(max((t["txn_date"] for t in txns), default="2000-01-01")))}
    return sorted((f for f in flagged if f["merchant"] not in recurring), key=lambda f: -f["amount"])[:3]


def overview(txns: list[dict], budgets: dict[str, int], today: date, month: str | None = None) -> dict:
    months = sorted({t["txn_date"][:7] for t in txns}, reverse=True)
    if month is None:
        month = months[0] if months else month_key(today)
        if len(months) > 1 and month == month_key(today) and today.day < 5:
            month = months[1]  # a month that has just begun says little
    before = previous_month(month)
    current, last = by_category(txns, month), by_category(txns, before)
    elapsed, length = _days_elapsed(month, today)
    spent = sum(current.values())
    in_month = [t for t in txns if t["txn_date"].startswith(month)]

    # Compare like with like: the same number of days in both months.
    same_days = _total([t for t in _spending(txns, before) if int(t["txn_date"][8:10]) <= elapsed])
    return {
        "month": month, "months": months, "days_elapsed": elapsed, "days_in_month": length,
        "transaction_count": len(in_month),
        "needs_review": sum(t["needs_review"] for t in txns),
        "spent": rupees(spent),
        "previous_spent_same_days": rupees(same_days) if last else None,
        "income": rupees(_total([t for t in in_month if t["category"] == INCOME])),
        "invested": rupees(_total([t for t in in_month if t["category"] == "Investments"])),
        "transferred": rupees(_total([t for t in in_month if t["category"] == "Transfers"])),
        "categories": [{"category": c, "spent": rupees(v), "share": round(100 * v / spent) if spent else 0,
                        "previous": rupees(last.get(c, 0)), "limit": rupees(budgets[c]) if c in budgets else None}
                       for c, v in current.items()],
        "daily": {"current": cumulative(txns, month, today), "previous": cumulative(txns, before, today) if last else []},
        "budgets": budget_status(txns, budgets, month, today),
        "bills": recurring_bills(txns, today),
        "unusual": unusual_payments(txns, month),
    }
