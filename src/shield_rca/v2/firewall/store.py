"""Isolated WAL SQLite Store for Firewall Management Telemetry (Phase 7.3).

Strictly separate from `artifacts/incidents/cyberheal.db`.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

DEFAULT_FIREWALL_DB = Path("artifacts/firewall/firewall_telemetry.db")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS capabilities (
    provider_id TEXT PRIMARY KEY,
    payload_json TEXT NOT NULL,
    updated_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS baselines (
    baseline_id TEXT PRIMARY KEY,
    config_hash TEXT NOT NULL,
    rule_count INTEGER NOT NULL,
    payload_json TEXT NOT NULL,
    created_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS drift_events (
    drift_id TEXT PRIMARY KEY,
    change_type TEXT NOT NULL,
    summary TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    observed_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS recommendations (
    recommendation_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    endpoint_id TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS managed_rules (
    managed_rule_id TEXT PRIMARY KEY,
    owner_tag TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    state TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_ts REAL NOT NULL,
    expires_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS verifications (
    verification_id TEXT PRIMARY KEY,
    managed_rule_id TEXT NOT NULL,
    outcome TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    verified_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS rollbacks (
    rollback_id TEXT PRIMARY KEY,
    managed_rule_id TEXT NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    entity_id TEXT,
    detail TEXT NOT NULL,
    created_ts REAL NOT NULL
);
"""


class FirewallTelemetryStore:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path or os.getenv("TRINETRA_FIREWALL_DB_PATH") or DEFAULT_FIREWALL_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._conn() as con:
            con.executescript(SCHEMA_SQL)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(str(self.db_path), timeout=10.0)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA journal_mode=WAL;")
            yield con
            con.commit()
        finally:
            con.close()

    def audit(self, event_type: str, entity_id: str | None, detail: str) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO audit_events (event_type, entity_id, detail, created_ts) VALUES (?,?,?,?)",
                (event_type, entity_id, detail[:500], time.time()),
            )

    def save_capability(self, cap: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO capabilities (provider_id, payload_json, updated_ts) VALUES (?,?,?) "
                "ON CONFLICT(provider_id) DO UPDATE SET payload_json=excluded.payload_json, updated_ts=excluded.updated_ts",
                (cap["provider_id"], json.dumps(cap), time.time()),
            )

    def list_capabilities(self) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM capabilities").fetchall()]

    def save_baseline(self, baseline: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO baselines (baseline_id, config_hash, rule_count, payload_json, created_ts) VALUES (?,?,?,?,?)",
                (baseline["baseline_id"], baseline["config_hash"], baseline["rule_count"], json.dumps(baseline), float(baseline["created_ts"])),
            )

    def latest_baseline(self) -> dict[str, Any] | None:
        with self._lock, self._conn() as con:
            row = con.execute("SELECT payload_json FROM baselines ORDER BY created_ts DESC LIMIT 1").fetchone()
            return json.loads(row["payload_json"]) if row else None

    def list_baselines(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM baselines ORDER BY created_ts DESC LIMIT ?", (limit,)).fetchall()]

    def record_drift(self, change_type: str, summary: str, payload: dict[str, Any]) -> dict[str, Any]:
        did = f"FWDRIFT-{uuid.uuid4().hex[:8].upper()}"
        now = time.time()
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO drift_events (drift_id, change_type, summary, payload_json, observed_ts) VALUES (?,?,?,?,?)",
                (did, change_type, summary[:400], json.dumps(payload), now),
            )
        return {"drift_id": did, "change_type": change_type, "summary": summary, "observed_ts": now}

    def list_drift(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            rows = con.execute("SELECT drift_id, change_type, summary, observed_ts FROM drift_events ORDER BY observed_ts DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def save_recommendation(self, rec: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO recommendations (recommendation_id, incident_id, endpoint_id, payload_json, created_ts) VALUES (?,?,?,?,?) "
                "ON CONFLICT(recommendation_id) DO UPDATE SET payload_json=excluded.payload_json",
                (rec["recommendation_id"], rec["incident_id"], rec["endpoint_id"], json.dumps(rec), float(rec["created_ts"])),
            )

    def list_recommendations(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM recommendations ORDER BY created_ts DESC LIMIT ?", (limit,)).fetchall()]

    def save_managed_rule(self, rule: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO managed_rules (managed_rule_id, owner_tag, incident_id, state, payload_json, created_ts, expires_ts) "
                "VALUES (?,?,?,?,?,?,?) ON CONFLICT(managed_rule_id) DO UPDATE SET state=excluded.state, payload_json=excluded.payload_json",
                (rule["managed_rule_id"], rule["owner_tag"], rule["incident_id"], rule["state"],
                 json.dumps(rule), float(rule["created_ts"]), float(rule["expires_ts"])),
            )

    def get_managed_rule(self, rule_id: str) -> dict[str, Any] | None:
        with self._lock, self._conn() as con:
            row = con.execute("SELECT payload_json FROM managed_rules WHERE managed_rule_id=?", (rule_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def list_managed_rules(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM managed_rules ORDER BY created_ts DESC LIMIT ?", (limit,)).fetchall()]

    def save_verification(self, ver: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO verifications (verification_id, managed_rule_id, outcome, payload_json, verified_ts) VALUES (?,?,?,?,?)",
                (ver["verification_id"], ver["managed_rule_id"], ver["outcome"], json.dumps(ver), time.time()),
            )

    def list_verifications(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM verifications ORDER BY verified_ts DESC LIMIT ?", (limit,)).fetchall()]

    def save_rollback(self, rb: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO rollbacks (rollback_id, managed_rule_id, status, payload_json, created_ts) VALUES (?,?,?,?,?)",
                (rb["rollback_id"], rb["managed_rule_id"], rb["status"], json.dumps(rb), time.time()),
            )

    def list_rollbacks(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM rollbacks ORDER BY created_ts DESC LIMIT ?", (limit,)).fetchall()]

    def list_audit(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [dict(r) for r in con.execute("SELECT * FROM audit_events ORDER BY seq DESC LIMIT ?", (limit,)).fetchall()]

    def integrity_check(self) -> str:
        with self._lock, self._conn() as con:
            return str(con.execute("PRAGMA integrity_check").fetchone()[0])
