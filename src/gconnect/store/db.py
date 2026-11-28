"""SQLite bağlantısı ve şema. WAL modu; tek sipariş ve event dedupe DB seviyesinde (UNIQUE)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    lead_id     TEXT PRIMARY KEY,
    data        TEXT NOT NULL,          -- Lead modelinin JSON'u
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS processed_events (
    event_id    TEXT PRIMARY KEY,       -- aynı event iki kez işlenmez
    lead_id     TEXT,
    type        TEXT,
    status      TEXT NOT NULL DEFAULT 'processing',  -- processing | done | failed | skipped
    error       TEXT,
    claimed_at  TEXT NOT NULL,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS orders (
    lead_id         TEXT PRIMARY KEY,   -- lead başına TEK sipariş
    quote_id        TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    status          TEXT NOT NULL,      -- pending | confirmed
    order_id        TEXT,
    yes_text        TEXT NOT NULL,
    yes_channel     TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    confirmed_at    TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    at          TEXT NOT NULL,
    lead_id     TEXT,
    event_id    TEXT,
    action      TEXT NOT NULL,
    outcome     TEXT NOT NULL,          -- sent | blocked | error | skipped
    detail      TEXT
);
CREATE INDEX IF NOT EXISTS idx_audit_lead ON audit_log(lead_id);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    conn.executescript(SCHEMA)
    return conn
