"""Dates in Indian time, wherever the server runs."""

from datetime import UTC, date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def today() -> date:
    return datetime.now(IST).date()


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
