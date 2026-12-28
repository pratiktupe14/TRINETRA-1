"""Isolated V3 offline SQLite adapter for future offline endpoint buffering (Phase 9.0C).

Refuses to target protected operational artifacts (including legacy cyberheal.db).
Never authorizes offline remediation or bypasses Guardian.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from shield_rca.v2.protected_guard import is_protected_artifact_path
from shield_rca.v3.core.exceptions import V3ProtectedPathError


OFFLINE_SCHEMA_VERSION = 1

_DDL = """
CREATE TABLE IF NOT EXISTS offline_schema_meta (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS offline_events (
    local_event_id TEXT PRIMARY KEY,
    endpoint_id TEXT NOT NULL,
    original_ts TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    payload_schema_version TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    delivery_status TEXT NOT NULL DEFAULT 'PENDING_SYNC',
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_sync_ts TEXT
);
CREATE INDEX IF NOT EXISTS ix_offline_events_status ON offline_events(delivery_status);
"""


class OfflineSqliteStore:
    def __init__(self, db_path: Path):
        resolved = Path(db_path).resolve()
        if is_protected_artifact_path(resolved):
            raise V3ProtectedPathError(f"Refusing offline V3 SQLite write target at protected artifact: {resolved.name}")
        self.db_path = resolved

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(str(self.db_path))
        try:
            con.execute("PRAGMA journal_mode=WAL;")
            con.execute("PRAGMA foreign_keys=ON;")
            con.executescript(_DDL)
            con.execute(
                "INSERT OR IGNORE INTO offline_schema_meta(version, applied_at) VALUES (?, ?)",
                (OFFLINE_SCHEMA_VERSION, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
            )
            con.commit()
        finally:
            con.close()

    def record_event(
        self,
        *,
        local_event_id: str,
        endpoint_id: str,
        idempotency_key: str,
        event_type: str,
        payload: dict[str, Any],
        payload_schema_version: str = "3.0.0",
    ) -> bool:
        """Insert idempotently. Returns True if newly inserted, False if duplicate key."""
        con = sqlite3.connect(str(self.db_path))
        try:
            cur = con.execute(
                """INSERT OR IGNORE INTO offline_events
                   (local_event_id, endpoint_id, original_ts, idempotency_key, payload_schema_version, event_type, payload_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    local_event_id,
                    endpoint_id,
                    time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    idempotency_key,
                    payload_schema_version,
                    event_type,
                    json.dumps(payload),
                ),
            )
            con.commit()
            return cur.rowcount == 1
        finally:
            con.close()

    def health(self) -> dict[str, Any]:
        if not self.db_path.exists():
            return {"status": "UNCONFIGURED", "exists": False, "schema_version": None, "event_count": 0, "pending_sync": 0}
        con = sqlite3.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True)
        try:
            integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
            ver = con.execute("SELECT MAX(version) FROM offline_schema_meta").fetchone()[0]
            total = con.execute("SELECT COUNT(*) FROM offline_events").fetchone()[0]
            pending = con.execute("SELECT COUNT(*) FROM offline_events WHERE delivery_status='PENDING_SYNC'").fetchone()[0]
            return {
                "status": "HEALTHY" if integrity == "ok" else "DEGRADED",
                "exists": True,
                "size_bytes": self.db_path.stat().st_size,
                "schema_version": ver,
                "event_count": int(total),
                "pending_sync": int(pending),
            }
        finally:
            con.close()
