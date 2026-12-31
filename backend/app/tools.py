"""
Tools the agent can call. Each one is ordinary Python scoped to one session.

Results go back to the model as JSON. Merchant names inside them come from SMS text that
anyone could have written, so the system prompt tells the model to treat them as data.
"""

import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from app import db, ingest, insights
from app.categories import NON_CONSUMPTION, SPEND_CATEGORIES
from app.clock import today
from app.retrieval import knowledge_base

logger = logging.getLogger("sahayak.tools")

_MONTH = {"type": "string", "description": "Month as YYYY-MM. Leave out for the current month.", "pattern": r"^\d{4}-\d{2}$"}
_BUDGET_CATEGORIES = [c for c in SPEND_CATEGORIES if c not in NON_CONSUMPTION]


@dataclass
class ToolContext:
    session_id: str
    user_message: str
    sources: list[dict] = field(default_factory=list)
    data_changed: bool = False


class ToolError(Exception):
    """A problem the model can explain or fix, such as a bad argument."""


def _month(value: str | None) -> str:
    if value is None:
        return insights.month_key(today())
    try:
        date.fromisoformat(f"{value}-01")
    except (ValueError, TypeError):
        raise ToolError("month must look like 2026-02") from None
    return value


def _positive(value, name: str, maximum: float = 1e8) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= maximum:
        raise ToolError(f"{name} must be a number above 0")
    return float(value)


def search_knowledge(ctx: ToolContext, query: str) -> dict:
    results = []
    for doc in knowledge_base().search(str(query)[:300]):
        known = next((s for s in ctx.sources if s["id"] == doc["id"]), None)
        if known is None:
            known = {"n": len(ctx.sources) + 1, "id": doc["id"], "title": doc["title"],
                     "category": doc["category"], "text": doc["text"]}
            ctx.sources.append(known)
        results.append({"source": known["n"], "title": known["title"], "text": known["text"]})
    return {"results": results}


def get_spending(ctx: ToolContext, month: str | None = None) -> dict:
    txns = db.list_transactions(ctx.session_id)
    if not txns:
        return {"empty": True, "note": "No transactions yet. The user can add bank messages or load sample data."}
    month = _month(month)
    before = insights.previous_month(month)
    current, last = insights.by_category(txns, month), insights.by_category(txns, before)
    return {
        "month": month, "total": insights.rupees(sum(current.values())),
        "previous_month": before, "previous_month_total": insights.rupees(sum(last.values())),
        "categories": {c: {"spent": insights.rupees(v), "previous_month": insights.rupees(last.get(c, 0))} for c, v in current.items()},
        "months_with_data": sorted({t["txn_date"][:7] for t in txns}),
        "note": "Totals leave out investments and transfers to people.",
    }


def find_transactions(ctx: ToolContext, merchant: str | None = None, category: str | None = None,
                      month: str | None = None, limit: int = 10) -> dict:
    rows = db.list_transactions(ctx.session_id)
    if month:
        rows = [r for r in rows if r["txn_date"].startswith(_month(month))]
    if merchant:
        rows = [r for r in rows if str(merchant).lower() in r["merchant"].lower()]
    if category:
        rows = [r for r in rows if r["category"].lower() == str(category).lower()]
    limit = max(1, min(int(limit), 25))
    debits = [r for r in rows if r["direction"] == "debit"]
    return {
        "matches": len(rows), "total_spent": insights.rupees(sum(r["amount_paise"] for r in debits)),
        "transactions": [{"date": r["txn_date"], "merchant": r["merchant"], "amount": insights.rupees(r["amount_paise"]),
                          "direction": r["direction"], "category": r["category"]} for r in rows[:limit]],
    }


def get_budgets(ctx: ToolContext, month: str | None = None) -> dict:
    budgets = db.get_budgets(ctx.session_id)
    if not budgets:
        return {"empty": True, "note": "No budgets set yet."}
    month = _month(month)
    return {"month": month, "budgets": insights.budget_status(db.list_transactions(ctx.session_id), budgets, month, today())}


def set_budget(ctx: ToolContext, category: str, monthly_limit: float) -> dict:
    if category not in _BUDGET_CATEGORIES:
        raise ToolError(f"category must be one of: {', '.join(_BUDGET_CATEGORIES)}")
    limit = _positive(monthly_limit, "monthly_limit")
    db.set_budget(ctx.session_id, category, round(limit * 100))
    ctx.data_changed = True
    return {"saved": True, "category": category, "monthly_limit": limit}


def get_upcoming_bills(ctx: ToolContext) -> dict:
    bills = insights.recurring_bills(db.list_transactions(ctx.session_id), today())
    return {"bills": bills, "total": round(sum(b["amount"] for b in bills), 2)}


def add_messages(ctx: ToolContext) -> dict:
    """Reads the user's own message on the server, so the model never has to copy bank text."""
    result = ingest.import_text(ctx.session_id, ctx.user_message)
    ctx.data_changed = result["added"] > 0
    return {
        "added": result["added"], "already_saved": result["duplicates"],
        "transactions": [{"date": r["txn_date"], "merchant": r["merchant"], "amount": insights.rupees(r["amount_paise"]),
                          "direction": r["direction"], "category": r["category"], "needs_review": bool(r["needs_review"])}
                         for r in result["rows"][:25]],
        "skipped": [s["reason"] for s in result["skipped"]],
    }


def plan_budget(ctx: ToolContext, monthly_income: float) -> dict:
    income = _positive(monthly_income, "monthly_income")
    return {"income": income, "needs_50": round(income * 0.5), "wants_30": round(income * 0.3), "savings_20": round(income * 0.2)}


@dataclass(frozen=True)
class Tool:
    run: Callable[..., dict]
    label: str
    description: str
    properties: dict
    required: tuple[str, ...] = ()

    def schema(self, name: str) -> dict:
        return {"type": "function", "function": {"name": name, "description": self.description, "parameters": {
            "type": "object", "properties": self.properties, "required": list(self.required), "additionalProperties": False}}}


TOOLS: dict[str, Tool] = {
    "search_knowledge": Tool(search_knowledge, "Searching the knowledge base",
        "Search articles on budgeting, saving, credit, UPI safety, Indian finance apps and how Sahayak works. "
        "Use it for any general finance or how-to question.",
        {"query": {"type": "string", "description": "What to look for, in plain English."}}, ("query",)),
    "get_spending": Tool(get_spending, "Adding up your spending",
        "Get the user's total and per-category spending for a month, compared with the month before.", {"month": _MONTH}),
    "find_transactions": Tool(find_transactions, "Looking through your payments",
        "List the user's payments, filtered by merchant, category or month. Returns the total of all matches.",
        {"merchant": {"type": "string", "description": "Part of a merchant name."},
         "category": {"type": "string", "enum": [*SPEND_CATEGORIES, "Income"]},
         "month": {**_MONTH, "description": "Month as YYYY-MM. Leave out for all months."},
         "limit": {"type": "integer", "minimum": 1, "maximum": 25}}),
    "get_budgets": Tool(get_budgets, "Checking your budgets",
        "Get each category budget: limit, spent, remaining, month-end projection and status.", {"month": _MONTH}),
    "set_budget": Tool(set_budget, "Saving a budget",
        "Save a monthly limit for a category. Only call this when the user asks to set or change a budget.",
        {"category": {"type": "string", "enum": _BUDGET_CATEGORIES},
         "monthly_limit": {"type": "number", "description": "Limit in rupees."}}, ("category", "monthly_limit")),
    "get_upcoming_bills": Tool(get_upcoming_bills, "Predicting upcoming bills",
        "Predict recurring bills and subscriptions: payee, amount and next date.", {}),
    "add_messages": Tool(add_messages, "Reading your bank messages",
        "Read and save the bank SMS messages contained in the user's current message. Takes no arguments. "
        "Only call this when the user has pasted a bank or UPI message.", {}),
    "plan_budget": Tool(plan_budget, "Working out a 50/30/20 split",
        "Split a monthly income using the 50/30/20 rule.",
        {"monthly_income": {"type": "number", "description": "Take-home income in rupees."}}, ("monthly_income",)),
}


def schemas() -> list[dict]:
    return [tool.schema(name) for name, tool in TOOLS.items()]


def run_tool(ctx: ToolContext, name: str, arguments: str | dict) -> tuple[dict, bool]:
    """Run a tool safely. Returns (result, ok); errors go back to the model as text it can act on."""
    tool = TOOLS.get(name)
    if tool is None:
        return {"error": f"Unknown tool: {re.sub(r'[^a-zA-Z_]', '', name)[:40]}"}, False
    try:
        args = arguments if isinstance(arguments, dict) else json.loads(arguments or "{}")
        if not isinstance(args, dict):
            raise ToolError("arguments must be an object")
        args = {k: v for k, v in args.items() if k in tool.properties and v is not None}
        missing = [r for r in tool.required if r not in args]
        if missing:
            raise ToolError(f"missing: {', '.join(missing)}")
        return tool.run(ctx, **args), True
    except (ToolError, ValueError) as error:  # ValueError covers bad JSON and a full workspace
        return {"error": str(error)[:200]}, False
    except Exception:
        logger.exception("Tool %s crashed", name)
        return {"error": "This tool failed. Tell the user this information is not available right now."}, False
