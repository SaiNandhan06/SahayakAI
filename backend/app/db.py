"""SQLite storage. Every query is scoped to one session, so one visitor cannot read another's data."""

import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.clock import now_iso
from app.config import settings

MAX_TRANSACTIONS = 5000

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, last_seen TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    txn_date TEXT NOT NULL,
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
    direction TEXT NOT NULL CHECK (direction IN ('debit', 'credit')),
    merchant TEXT NOT NULL, merchant_key TEXT NOT NULL,
    category TEXT NOT NULL, confidence REAL NOT NULL, needs_review INTEGER NOT NULL,
    bank TEXT, account_last4 TEXT,
    fingerprint TEXT NOT NULL,
    UNIQUE (session_id, fingerprint)
);
CREATE INDEX IF NOT EXISTS idx_txn_session_date ON transactions (session_id, txn_date);
CREATE TABLE IF NOT EXISTS budgets (
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    category TEXT NOT NULL, limit_paise INTEGER NOT NULL CHECK (limit_paise > 0),
    PRIMARY KEY (session_id, category)
);
CREATE TABLE IF NOT EXISTS overrides (
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    merchant_key TEXT NOT NULL, category TEXT NOT NULL,
    PRIMARY KEY (session_id, merchant_key)
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    role TEXT NOT NULL, content TEXT NOT NULL, meta TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_msg_session ON messages (session_id, id);
"""


@contextmanager
def connect():
    conn = sqlite3.connect(settings.db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA secure_delete = ON")
    try:
        with conn:  # commit on success, roll back on error
            yield conn
    finally:
        conn.close()


def init() -> None:
    Path(settings.db_path).parent.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(_SCHEMA)
    purge_expired()


# ── Sessions ────────────────────────────────────────────────────────────────

def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session() -> str:
    """Return a random token. Only its hash is stored, so a leaked database cannot be used to log in."""
    token = secrets.token_urlsafe(32)
    with connect() as conn:
        conn.execute("INSERT INTO sessions VALUES (?, ?, ?)", (_hash(token), now_iso(), now_iso()))
    return token


def resolve_session(token: str) -> str | None:
    session_id = _hash(token)
    cutoff = (datetime.now(UTC) - timedelta(days=settings.session_ttl_days)).isoformat(timespec="seconds")
    with connect() as conn:
        row = conn.execute("SELECT last_seen FROM sessions WHERE id = ? AND last_seen > ?", (session_id, cutoff)).fetchone()
        if row is None:
            return None
        if row["last_seen"][:13] != now_iso()[:13]:  # at most one write per hour
            conn.execute("UPDATE sessions SET last_seen = ? WHERE id = ?", (now_iso(), session_id))
    return session_id


def delete_session(session_id: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))


def purge_expired() -> int:
    cutoff = (datetime.now(UTC) - timedelta(days=settings.session_ttl_days)).isoformat(timespec="seconds")
    with connect() as conn:
        return conn.execute("DELETE FROM sessions WHERE last_seen <= ?", (cutoff,)).rowcount


# ── Transactions ────────────────────────────────────────────────────────────

def add_transactions(session_id: str, rows: list[dict]) -> int:
    """Insert rows and skip duplicates. Returns how many were new."""
    added = 0
    with connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM transactions WHERE session_id = ?", (session_id,)).fetchone()[0]
        if count + len(rows) > MAX_TRANSACTIONS:
            raise ValueError(f"This workspace is full ({MAX_TRANSACTIONS} transactions).")
        for row in rows:
            added += conn.execute(
                """INSERT OR IGNORE INTO transactions
                   (session_id, txn_date, amount_paise, direction, merchant, merchant_key, category,
                    confidence, needs_review, bank, account_last4, fingerprint)
                   VALUES (:session_id, :txn_date, :amount_paise, :direction, :merchant, :merchant_key, :category,
                    :confidence, :needs_review, :bank, :account_last4, :fingerprint)""",
                {**row, "session_id": session_id},
            ).rowcount
    return added


def list_transactions(session_id: str) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM transactions WHERE session_id = ? ORDER BY txn_date DESC, id DESC", (session_id,)
        ).fetchall()
    return [{**dict(r), "needs_review": bool(r["needs_review"])} for r in rows]


def set_category(session_id: str, txn_id: int, category: str) -> int | None:
    """Fix a category, remember it for that merchant, and update that merchant's other payments."""
    with connect() as conn:
        row = conn.execute(
            "SELECT merchant_key FROM transactions WHERE id = ? AND session_id = ? AND direction = 'debit'",
            (txn_id, session_id),
        ).fetchone()
        if row is None:
            return None
        key = row["merchant_key"]
        conn.execute("INSERT OR REPLACE INTO overrides VALUES (?, ?, ?)", (session_id, key, category))
        return conn.execute(
            """UPDATE transactions SET category = ?, confidence = 1, needs_review = 0
               WHERE session_id = ? AND merchant_key = ? AND direction = 'debit'""",
            (category, session_id, key),
        ).rowcount


def delete_transaction(session_id: str, txn_id: int) -> bool:
    with connect() as conn:
        return conn.execute("DELETE FROM transactions WHERE id = ? AND session_id = ?", (txn_id, session_id)).rowcount > 0


def get_overrides(session_id: str) -> dict[str, str]:
    with connect() as conn:
        rows = conn.execute("SELECT merchant_key, category FROM overrides WHERE session_id = ?", (session_id,)).fetchall()
    return {r["merchant_key"]: r["category"] for r in rows}


# ── Budgets ─────────────────────────────────────────────────────────────────

def get_budgets(session_id: str) -> dict[str, int]:
    with connect() as conn:
        rows = conn.execute("SELECT category, limit_paise FROM budgets WHERE session_id = ?", (session_id,)).fetchall()
    return {r["category"]: r["limit_paise"] for r in rows}


def set_budget(session_id: str, category: str, limit_paise: int | None) -> None:
    with connect() as conn:
        if limit_paise is None:
            conn.execute("DELETE FROM budgets WHERE session_id = ? AND category = ?", (session_id, category))
        else:
            conn.execute("INSERT OR REPLACE INTO budgets VALUES (?, ?, ?)", (session_id, category, limit_paise))


# ── Chat messages ───────────────────────────────────────────────────────────

def add_exchange(session_id: str, question: str, answer: str, meta: dict) -> None:
    """Save a question and its answer together, so history never holds half a turn."""
    with connect() as conn:
        conn.execute("INSERT INTO messages (session_id, role, content, created_at) VALUES (?, 'user', ?, ?)",
                     (session_id, question, now_iso()))
        conn.execute("INSERT INTO messages (session_id, role, content, meta, created_at) VALUES (?, 'assistant', ?, ?, ?)",
                     (session_id, answer, json.dumps(meta), now_iso()))


def get_messages(session_id: str, limit: int = 100) -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT role, content, meta, created_at FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                            (session_id, limit)).fetchall()
    return [{**dict(r), "meta": json.loads(r["meta"])} for r in reversed(rows)]


def clear_messages(session_id: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
