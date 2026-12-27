"""Isolated WAL SQLite Store for Phase 7.9 Unified CyberHeal v2 Orchestration."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

DEFAULT_CHV2_DB = Path("artifacts/cyberheal_v2/cyberheal_v2.db")
SCHEMA_VERSION = 1


class CyberHealV2Store:
    def __init__(self, db_path: str | Path | None = None) -> None:
        env_path = os.getenv("TRINETRA_CYBERHEAL_V2_DB_PATH", "").strip()
        self.db_path = Path(db_path or env_path or DEFAULT_CHV2_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
                CREATE TABLE IF NOT EXISTS unified_incidents (
                    incident_id TEXT PRIMARY KEY,
                    severity TEXT,
                    triage_outcome TEXT,
                    ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS workflows (
                    workflow_id TEXT PRIMARY KEY,
                    idempotency_key TEXT UNIQUE,
                    scenario_id TEXT,
                    final_state TEXT,
                    ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS learning_records (
                    record_id TEXT PRIMARY KEY,
                    workflow_id TEXT,
                    outcome_state TEXT,
                    ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS v2_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT,
                    subject_id TEXT,
                    detail TEXT,
                    ts REAL
                );
                """
            )
            conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES('schema_version', ?)", (str(SCHEMA_VERSION),))

    def save_incident(self, inc: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO unified_incidents VALUES(?,?,?,?,?)", (inc["incident_id"], inc["severity"], inc["triage_outcome"], inc["evidence_timestamp"], json.dumps(inc, default=str)))

    def list_incidents(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM unified_incidents ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def get_workflow_by_idem(self, idempotency_key: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM workflows WHERE idempotency_key=?", (idempotency_key,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def save_workflow(self, wf: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO workflows VALUES(?,?,?,?,?,?)", (wf["workflow_id"], wf["idempotency_key"], wf.get("scenario_id", ""), wf["final_state"], wf["ts"], json.dumps(wf, default=str)))

    def list_workflows(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM workflows ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def save_learning(self, rec: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO learning_records VALUES(?,?,?,?,?)", (rec["record_id"], rec["workflow_id"], rec["outcome_state"], rec["ts"], json.dumps(rec, default=str)))

    def list_learning(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM learning_records ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def audit(self, event_type: str, subject_id: str, detail: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("INSERT INTO v2_audit(event_type, subject_id, detail, ts) VALUES(?,?,?,?)", (event_type, subject_id, str(detail)[:1000], time.time()))

    def list_audit(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT id, event_type, subject_id, detail, ts FROM v2_audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def integrity_check(self) -> str:
        with self._lock, self._connect() as conn:
            return str(conn.execute("PRAGMA integrity_check").fetchone()[0])
