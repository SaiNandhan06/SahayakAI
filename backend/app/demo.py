"""
Demo mode: used when no API key is set, so the app always runs.

It chooses tools with keyword rules and fills in sentence templates. It is not an LLM and
the UI says so. The numbers are real, because it calls the same tools as the live agent.
"""

import re
from datetime import date

from app.categories import NON_CONSUMPTION, SPEND_CATEGORIES
from app.insights import inr
from app.sms_parser import parse_sms, split_messages

_CATEGORY_WORDS = {
    "food": "Food & Dining", "dining": "Food & Dining", "grocer": "Groceries", "travel": "Travel", "bill": "Bills & Utilities",
    "utilit": "Bills & Utilities", "shopping": "Shopping", "health": "Health", "entertainment": "Entertainment", "education": "Education",
}
_NUMBER = re.compile(r"(?:₹|rs\.?|inr)?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|lakh|lakhs)?\b", re.I)


def _amount(text: str) -> float | None:
    values = []
    for number, unit in _NUMBER.findall(text):
        scale = {"k": 1e3, "lakh": 1e5, "lakhs": 1e5}.get(unit.lower(), 1)
        values.append(float(number.replace(",", "")) * scale)
    return max(values, default=None)


def choose_tools(message: str) -> list[tuple[str, dict]]:
    text = message.lower()

    def has(pattern: str) -> bool:
        return re.search(pattern, text) is not None

    if any(parse_sms(m).ok for m in split_messages(message)[:20]) and has(r"debited|credited|a/c|upi|ref|info"):
        return [("add_messages", {})]
    category = next((c for word, c in _CATEGORY_WORDS.items() if word in text), None)
    amount = _amount(message)
    mine = has(r"\b(my|i|me|am i|did i|have i)\b")

    if has(r"\b(set|change|create|make|limit)\b") and has(r"budget|limit") and category and amount:
        return [("set_budget", {"category": category, "monthly_limit": amount})]
    if has(r"\b(salary|income|earn)\b|50/30/20") and amount and amount >= 1000:
        return [("plan_budget", {"monthly_income": amount}), ("search_knowledge", {"query": "50/30/20 rule"})]
    if has(r"\b(upcoming|coming up|next|recurring|due|subscriptions?)\b") and has(r"bill|subscription|payment|due") and not has(r"how do|minimum"):
        return [("get_upcoming_bills", {})]
    if has(r"budget|overspend|over my limit") and mine and not has(r"how (do|does|should|to)"):
        return [("get_budgets", {}), ("get_spending", {})]
    if mine and has(r"spen[dt]|expenses|money go|where did") and not has(r"how (do|can|should|to)\b|reduce|cut"):
        return [("find_transactions", {"category": category, "limit": 5}), ("get_spending", {})] if category else [("get_spending", {})]
    return [("search_knowledge", {"query": message})]


def _money(value: float) -> str:
    return inr(value * 100)


def _month(month: str) -> str:
    return date.fromisoformat(f"{month}-01").strftime("%B %Y")


def _one(name: str, r: dict) -> str:
    if "error" in r:
        return f"I could not do that: {r['error']}."
    if r.get("empty"):
        return r["note"]
    if name == "add_messages":
        if not r["transactions"]:
            return "I could not find a completed payment in that message. " + " ".join(r["skipped"][:1])
        lines = [f"- **{t['merchant']}**: {_money(t['amount'])} on {t['date']}, {t['category']}"
                 + (" (please check this category)" if t["needs_review"] else "") for t in r["transactions"]]
        head = f"Saved {r['added']} transaction{'s' if r['added'] != 1 else ''}." if r["added"] else "These were already saved."
        return head + "\n" + "\n".join(lines)
    if name == "set_budget":
        return f"Your monthly {r['category']} budget is now **{_money(r['monthly_limit'])}**."
    if name == "plan_budget":
        return (f"For {_money(r['income'])} a month, the 50/30/20 split is:\n- **Needs:** {_money(r['needs_50'])}\n"
                f"- **Wants:** {_money(r['wants_30'])}\n- **Savings:** {_money(r['savings_20'])}")
    if name == "get_upcoming_bills":
        if not r["bills"]:
            return "I have not found any monthly bills yet. I need at least two months of payments to spot them."
        return (f"I expect {len(r['bills'])} recurring payments, about **{_money(r['total'])}** in total:\n"
                + "\n".join(f"- **{b['merchant']}**: {_money(b['amount'])} around {b['next_date']}" for b in r["bills"]))
    if name == "get_budgets":
        words = {"over": "over the limit", "at_risk": "close to the limit or on pace to pass it", "ok": "on track"}
        return "\n".join(f"- **{b['category']}**: {_money(b['spent'])} of {_money(b['limit'])}, {words[b['status']]}" for b in r["budgets"])
    if name == "find_transactions":
        if not r["matches"]:
            return "I found no matching payments."
        return (f"I found {r['matches']} payments adding up to **{_money(r['total_spent'])}** across all months. The latest:\n"
                + "\n".join(f"- {t['date']}: {t['merchant']}, {_money(t['amount'])}" for t in r["transactions"]))
    if name == "get_spending":
        if not r["total"]:
            return f"There is no spending recorded for {_month(r['month'])}."
        top = list(r["categories"].items())[:4]
        change = r["total"] - r["previous_month_total"]
        compared = (f", {_money(abs(change))} {'more' if change > 0 else 'less'} than {_month(r['previous_month'])}" if r["previous_month_total"] else "")
        return (f"In {_month(r['month'])} you spent **{_money(r['total'])}**{compared}. The biggest categories:\n"
                + "\n".join(f"- **{c}**: {_money(v['spent'])}" for c, v in top))
    if name == "search_knowledge":
        first = r["results"][0] if r["results"] else None
        return f"{first['text']} [{first['source']}]" if first else "I could not find an article about that."
    return ""


def write_answer(results: list[tuple[str, dict]]) -> str:
    return "\n\n".join(filter(None, (_one(name, r) for name, r in results)))


assert set(_CATEGORY_WORDS.values()) <= set(SPEND_CATEGORIES) - NON_CONSUMPTION
