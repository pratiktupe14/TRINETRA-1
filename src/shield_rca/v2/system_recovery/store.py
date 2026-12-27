"""Isolated WAL SQLite Store for Phase 7.5 System Recovery Telemetry."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

DEFAULT_RECOVERY_DB = Path("artifacts/system_recovery/system_recovery.db")
SCHEMA_VERSION = 1


class SystemRecoveryStore:
    def __init__(self, db_path: str | Path | None = None) -> None:
        env_path = os.getenv("TRINETRA_RECOVERY_DB_PATH", "").strip()
        self.db_path = Path(db_path or env_path or DEFAULT_RECOVERY_DB)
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
                CREATE TABLE IF NOT EXISTS os_observations (
                    observation_id TEXT PRIMARY KEY,
                    collection_ts REAL,
                    severity TEXT,
                    overall_health TEXT,
                    payload_json TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_os_obs_ts ON os_observations(collection_ts DESC);
                CREATE TABLE IF NOT EXISTS diagnostic_capabilities (
                    provider_id TEXT PRIMARY KEY,
                    capability_state TEXT,
                    checked_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS applications (
                    app_id TEXT PRIMARY KEY,
                    app_name TEXT,
                    is_owned_fixture INTEGER,
                    last_health_state TEXT,
                    registered_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS service_findings (
                    finding_id TEXT PRIMARY KEY,
                    service_name TEXT,
                    classification TEXT,
                    detected_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS config_baselines (
                    baseline_id TEXT PRIMARY KEY,
                    app_id TEXT,
                    canonical_hash TEXT,
                    created_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS diagnoses (
                    diagnosis_id TEXT PRIMARY KEY,
                    incident_id TEXT,
                    target_id TEXT,
                    created_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS recovery_proposals (
                    action_id TEXT PRIMARY KEY,
                    incident_id TEXT,
                    category TEXT,
                    plan_hash TEXT,
                    created_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS recovery_executions (
                    exec_id TEXT PRIMARY KEY,
                    action_id TEXT,
                    execution_environment TEXT,
                    verification_status TEXT,
                    rollback_status TEXT,
                    duration_ms REAL,
                    created_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS recovery_audit (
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
        placeholders = ",".join("?" for _ in cols)
        with self._lock, self._connect() as conn:
            conn.execute(f"INSERT OR REPLACE INTO {table}({','.join(cols)}) VALUES({placeholders})", vals)

    def _list(self, table: str, order_by: str, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(f"SELECT payload_json FROM {table} ORDER BY {order_by} LIMIT ?", (limit,)).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def save_observation(self, obs: dict[str, Any]) -> None:
        self._put(
            "os_observations",
            "observation_id",
            obs["observation_id"],
            {"collection_ts": obs["collection_ts"], "severity": obs["severity"], "overall_health": obs["overall_health"]},
            obs,
        )
        # Bound retention to 200 latest snapshots
        with self._lock, self._connect() as conn:
            conn.execute(
                "DELETE FROM os_observations WHERE observation_id NOT IN (SELECT observation_id FROM os_observations ORDER BY collection_ts DESC LIMIT 200)"
            )

    def list_observations(self, limit: int = 50) -> list[dict[str, Any]]:
        return self._list("os_observations", "collection_ts DESC", limit)

    def save_capability(self, cap: dict[str, Any]) -> None:
        self._put(
            "diagnostic_capabilities",
            "provider_id",
            cap["provider_id"],
            {"capability_state": cap["capability_state"], "checked_ts": cap["checked_ts"]},
            cap,
        )

    def list_capabilities(self) -> list[dict[str, Any]]:
        return self._list("diagnostic_capabilities", "provider_id ASC", 100)

    def save_application(self, app: dict[str, Any]) -> None:
        self._put(
            "applications",
            "app_id",
            app["app_id"],
            {
                "app_name": app["app_name"],
                "is_owned_fixture": 1 if app.get("is_owned_fixture") else 0,
                "last_health_state": app.get("last_health_state", "UNKNOWN"),
                "registered_ts": app.get("registered_ts", time.time()),
            },
            app,
        )

    def get_application(self, app_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM applications WHERE app_id=?", (app_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def list_applications(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("applications", "registered_ts DESC", limit)

    def save_service_finding(self, f: dict[str, Any]) -> None:
        self._put(
            "service_findings",
            "finding_id",
            f["finding_id"],
            {"service_name": f["service_name"], "classification": f["classification"], "detected_ts": f["detected_ts"]},
            f,
        )

    def list_service_findings(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("service_findings", "detected_ts DESC", limit)

    def save_config_baseline(self, b: dict[str, Any]) -> None:
        self._put(
            "config_baselines",
            "baseline_id",
            b["baseline_id"],
            {"app_id": b["app_id"], "canonical_hash": b["canonical_hash"], "created_ts": b["created_ts"]},
            b,
        )

    def list_config_baselines(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("config_baselines", "created_ts DESC", limit)

    def save_diagnosis(self, d: dict[str, Any]) -> None:
        self._put(
            "diagnoses",
            "diagnosis_id",
            d["diagnosis_id"],
            {"incident_id": d["incident_id"], "target_id": d["target_id"], "created_ts": d["created_ts"]},
            d,
        )

    def list_diagnoses(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("diagnoses", "created_ts DESC", limit)

    def save_proposal(self, p: dict[str, Any]) -> None:
        self._put(
            "recovery_proposals",
            "action_id",
            p["action_id"],
            {"incident_id": p["incident_id"], "category": p["category"], "plan_hash": p["plan_hash"], "created_ts": time.time()},
            p,
        )

    def get_proposal(self, action_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM recovery_proposals WHERE action_id=?", (action_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def list_proposals(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("recovery_proposals", "created_ts DESC", limit)

    def save_execution(self, e: dict[str, Any]) -> None:
        self._put(
            "recovery_executions",
            "exec_id",
            e["exec_id"],
            {
                "action_id": e["action_id"],
                "execution_environment": e.get("execution_environment", "SIMULATION"),
                "verification_status": e.get("verification_status", "INSUFFICIENT_EVIDENCE"),
                "rollback_status": e.get("rollback_status", "NONE"),
                "duration_ms": float(e.get("duration_ms", 0.0)),
                "created_ts": e.get("created_ts", time.time()),
            },
            e,
        )

    def list_executions(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("recovery_executions", "created_ts DESC", limit)

    def audit(self, event_type: str, subject_id: str, detail: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO recovery_audit(event_type, subject_id, detail, ts) VALUES(?,?,?,?)",
                (event_type, subject_id, str(detail)[:1000], time.time()),
            )

    def list_audit(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT id, event_type, subject_id, detail, ts FROM recovery_audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def integrity_check(self) -> str:
        with self._lock, self._connect() as conn:
            return str(conn.execute("PRAGMA integrity_check").fetchone()[0])
