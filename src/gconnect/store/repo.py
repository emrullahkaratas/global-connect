"""Repository katmanı. Tüm kritik kontroller tek transaction içinde (BEGIN IMMEDIATE)."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from gconnect.domain.models import Lead, utcnow


def _now() -> str:
    return utcnow().isoformat()


@contextmanager
def tx(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


class LeadRepo:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def get(self, lead_id: str) -> Lead | None:
        row = self.conn.execute("SELECT data FROM leads WHERE lead_id=?", (lead_id,)).fetchone()
        return Lead.model_validate_json(row["data"]) if row else None

    def upsert(self, lead: Lead) -> None:
        self.conn.execute(
            "INSERT INTO leads(lead_id, data, updated_at) VALUES(?,?,?) "
            "ON CONFLICT(lead_id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at",
            (lead.lead_id, lead.model_dump_json(), _now()),
        )

    def all(self) -> list[Lead]:
        return [Lead.model_validate_json(r["data"]) for r in self.conn.execute("SELECT data FROM leads")]


class EventRepo:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def claim(self, event_id: str, lead_id: str | None, type_: str) -> bool:
        """Event'i işlemek için sahiplen. Daha önce görüldüyse False (dedupe)."""
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO processed_events(event_id, lead_id, type, claimed_at) VALUES(?,?,?,?)",
            (event_id, lead_id, type_, _now()),
        )
        return cur.rowcount == 1

    def finish(self, event_id: str, status: str = "done", error: str | None = None) -> None:
        self.conn.execute(
            "UPDATE processed_events SET status=?, error=?, finished_at=? WHERE event_id=?",
            (status, error, _now(), event_id),
        )

    def stuck(self) -> list[str]:
        """Çökme sonrası yarım kalmış event'ler (yeniden işlenecek, aynı idempotency key ile)."""
        rows = self.conn.execute("SELECT event_id FROM processed_events WHERE status='processing'")
        return [r["event_id"] for r in rows]


class OrderRepo:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def reserve(self, lead_id: str, quote_id: str, idem_key: str, yes_text: str, yes_channel: str) -> bool:
        """API çağrısından ÖNCE yer ayır. Lead için kayıt varsa False -> ikinci sipariş imkânsız.

        Aynı idempotency key ile 'pending' kayıt varsa (çökme sonrası retry) True döner.
        """
        with tx(self.conn):
            row = self.conn.execute(
                "SELECT idempotency_key, status FROM orders WHERE lead_id=?", (lead_id,)
            ).fetchone()
            if row is not None:
                return row["idempotency_key"] == idem_key and row["status"] == "pending"
            self.conn.execute(
                "INSERT INTO orders(lead_id, quote_id, idempotency_key, status, yes_text, yes_channel, created_at) "
                "VALUES(?,?,?,?,?,?,?)",
                (lead_id, quote_id, idem_key, "pending", yes_text, yes_channel, _now()),
            )
            return True

    def confirm(self, lead_id: str, order_id: str) -> None:
        self.conn.execute(
            "UPDATE orders SET status='confirmed', order_id=?, confirmed_at=? WHERE lead_id=?",
            (order_id, _now(), lead_id),
        )

    def release(self, lead_id: str) -> None:
        """Sunucu siparişi KESİN reddettiyse (4xx) rezervasyonu kaldır. Ağ hatasında çağırma."""
        self.conn.execute("DELETE FROM orders WHERE lead_id=? AND status='pending'", (lead_id,))

    def get(self, lead_id: str) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM orders WHERE lead_id=?", (lead_id,)).fetchone()


class AuditRepo:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def log(self, action: str, outcome: str, *, lead_id: str | None = None,
            event_id: str | None = None, detail: dict | str | None = None) -> None:
        d = json.dumps(detail, ensure_ascii=False, default=str) if isinstance(detail, dict) else detail
        self.conn.execute(
            "INSERT INTO audit_log(at, lead_id, event_id, action, outcome, detail) VALUES(?,?,?,?,?,?)",
            (_now(), lead_id, event_id, action, outcome, d),
        )

    def for_lead(self, lead_id: str) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM audit_log WHERE lead_id=? ORDER BY id", (lead_id,)))
