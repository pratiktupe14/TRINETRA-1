"""Isolated WAL SQLite Store for Phase 7.6 Containment Telemetry."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

DEFAULT_CONTAINMENT_DB = Path("artifacts/containment/containment.db")
SCHEMA_VERSION = 1


class ContainmentStore:
    def __init__(self, db_path: str | Path | None = None) -> None:
        env_path = os.getenv("TRINETRA_CONTAINMENT_DB_PATH", "").strip()
        self.db_path = Path(db_path or env_path or DEFAULT_CONTAINMENT_DB)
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
                CREATE TABLE IF NOT EXISTS managed_endpoints (
                    managed_endpoint_id TEXT PRIMARY KEY,
                    enrollment_class TEXT,
                    containment_state TEXT,
                    updated_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS providers (
                    provider_id TEXT PRIMARY KEY,
                    status TEXT,
                    checked_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS trust_assessments (
                    assessment_id TEXT PRIMARY KEY,
                    managed_endpoint_id TEXT,
                    posture TEXT,
                    assessed_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS containment_proposals (
                    proposal_id TEXT PRIMARY KEY,
                    managed_endpoint_id TEXT,
                    category TEXT,
                    plan_hash TEXT,
                    created_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS lifecycle_events (
                    event_id TEXT PRIMARY KEY,
                    proposal_id TEXT,
                    managed_endpoint_id TEXT,
                    state TEXT,
                    execution_environment TEXT,
                    verification_status TEXT,
                    created_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS recovery_assessments (
                    assessment_id TEXT PRIMARY KEY,
                    managed_endpoint_id TEXT,
                    eligibility TEXT,
                    assessed_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS reintegration_records (
                    record_id TEXT PRIMARY KEY,
                    managed_endpoint_id TEXT,
                    status TEXT,
                    created_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS containment_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT,
                    subject_id TEXT,
                    detail TEXT,
                    ts REAL
                );
                """
            )
            conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES('schema_version', ?)", (str(SCHEMA_VERSION),))

    def _put(self, table: str, key_col: str, key_val: str, extra: dict[str, Any], payload: dict[str, Any]) -> None:
        cols = [key_col, *extra.keys(), "payload_json"]
        vals = [key_val, *extra.values(), json.dumps(payload, default=str)]
        with self._lock, self._connect() as conn:
            conn.execute(f"INSERT OR REPLACE INTO {table}({','.join(cols)}) VALUES({','.join('?' for _ in cols)})", vals)

    def _list(self, table: str, order_by: str, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(f"SELECT payload_json FROM {table} ORDER BY {order_by} LIMIT ?", (limit,)).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def save_endpoint(self, ep: dict[str, Any]) -> None:
        self._put("managed_endpoints", "managed_endpoint_id", ep["managed_endpoint_id"], {"enrollment_class": ep["enrollment_class"], "containment_state": ep["containment_state"], "updated_ts": time.time()}, ep)

    def get_endpoint(self, ep_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM managed_endpoints WHERE managed_endpoint_id=?", (ep_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def list_endpoints(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("managed_endpoints", "updated_ts DESC", limit)

    def save_provider(self, prov: dict[str, Any]) -> None:
        self._put("providers", "provider_id", prov["provider_id"], {"status": prov["overall_state"], "checked_ts": prov["checked_ts"]}, prov)

    def list_providers(self) -> list[dict[str, Any]]:
        return self._list("providers", "provider_id ASC", 50)

    def save_trust(self, t: dict[str, Any]) -> None:
        self._put("trust_assessments", "assessment_id", t["assessment_id"], {"managed_endpoint_id": t["managed_endpoint_id"], "posture": t["posture"], "assessed_ts": t["assessed_ts"]}, t)

    def list_trust(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("trust_assessments", "assessed_ts DESC", limit)

    def save_proposal(self, p: dict[str, Any]) -> None:
        self._put("containment_proposals", "proposal_id", p["proposal_id"], {"managed_endpoint_id": p["managed_endpoint_id"], "category": p["category"], "plan_hash": p["plan_hash"], "created_ts": time.time()}, p)

    def list_proposals(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("containment_proposals", "created_ts DESC", limit)

    def save_lifecycle_event(self, ev: dict[str, Any]) -> None:
        self._put("lifecycle_events", "event_id", ev["event_id"], {"proposal_id": ev["proposal_id"], "managed_endpoint_id": ev["managed_endpoint_id"], "state": ev["state"], "execution_environment": ev.get("execution_environment", "SIMULATION"), "verification_status": ev.get("verification_status", "VERIFICATION_PENDING"), "created_ts": ev.get("created_ts", time.time())}, ev)

    def list_lifecycle_events(self, limit: int = 200) -> list[dict[str, Any]]:
        return self._list("lifecycle_events", "created_ts DESC", limit)

    def save_recovery_assessment(self, r: dict[str, Any]) -> None:
        self._put("recovery_assessments", "assessment_id", r["assessment_id"], {"managed_endpoint_id": r["managed_endpoint_id"], "eligibility": r["eligibility"], "assessed_ts": r["assessed_ts"]}, r)

    def list_recovery_assessments(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("recovery_assessments", "assessed_ts DESC", limit)

    def save_reintegration(self, rec: dict[str, Any]) -> None:
        self._put("reintegration_records", "record_id", rec["record_id"], {"managed_endpoint_id": rec["managed_endpoint_id"], "status": rec["status"], "created_ts": rec.get("created_ts", time.time())}, rec)

    def list_reintegrations(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("reintegration_records", "created_ts DESC", limit)

    def audit(self, event_type: str, subject_id: str, detail: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("INSERT INTO containment_audit(event_type, subject_id, detail, ts) VALUES(?,?,?,?)", (event_type, subject_id, str(detail)[:1000], time.time()))

    def list_audit(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT id, event_type, subject_id, detail, ts FROM containment_audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def integrity_check(self) -> str:
        with self._lock, self._connect() as conn:
            return str(conn.execute("PRAGMA integrity_check").fetchone()[0])
