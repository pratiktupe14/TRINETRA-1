"""Isolated WAL SQLite Store for Phase 7.7 Backup & Data Recovery Telemetry."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

DEFAULT_BACKUP_DB = Path("artifacts/backup_recovery/backup_recovery.db")
SCHEMA_VERSION = 1


class BackupRecoveryStore:
    def __init__(self, db_path: str | Path | None = None) -> None:
        env_path = os.getenv("TRINETRA_BACKUP_DB_PATH", "").strip()
        self.db_path = Path(db_path or env_path or DEFAULT_BACKUP_DB)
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
                CREATE TABLE IF NOT EXISTS scopes (
                    scope_id TEXT PRIMARY KEY,
                    display_name TEXT,
                    registered_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS backups (
                    backup_id TEXT PRIMARY KEY,
                    scope_id TEXT,
                    version_number INTEGER,
                    created_ts REAL,
                    integrity_status TEXT,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS recovery_points (
                    recovery_point_id TEXT PRIMARY KEY,
                    backup_id TEXT,
                    scope_id TEXT,
                    created_ts REAL,
                    status TEXT,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS ransomware_assessments (
                    assessment_id TEXT PRIMARY KEY,
                    scope_id TEXT,
                    posture TEXT,
                    assessed_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS recovery_plans (
                    plan_id TEXT PRIMARY KEY,
                    scope_id TEXT,
                    plan_hash TEXT,
                    created_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS restoration_runs (
                    run_id TEXT PRIMARY KEY,
                    plan_id TEXT,
                    verification_status TEXT,
                    duration_ms REAL,
                    created_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS backup_audit (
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

    def save_scope(self, s: dict[str, Any]) -> None:
        self._put("scopes", "scope_id", s["scope_id"], {"display_name": s["display_name"], "registered_ts": s.get("registered_ts", time.time())}, s)

    def get_scope(self, scope_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM scopes WHERE scope_id=?", (scope_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def list_scopes(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("scopes", "registered_ts DESC", limit)

    def save_backup(self, b: dict[str, Any]) -> None:
        self._put("backups", "backup_id", b["backup_id"], {"scope_id": b["scope_id"], "version_number": b["version_number"], "created_ts": b["created_ts"], "integrity_status": b["integrity_status"]}, b)

    def get_backup(self, backup_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM backups WHERE backup_id=?", (backup_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def list_backups(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("backups", "created_ts DESC", limit)

    def save_recovery_point(self, rp: dict[str, Any]) -> None:
        self._put("recovery_points", "recovery_point_id", rp["recovery_point_id"], {"backup_id": rp["backup_id"], "scope_id": rp["scope_id"], "created_ts": rp["created_ts"], "status": rp["status"]}, rp)

    def get_recovery_point(self, rp_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM recovery_points WHERE recovery_point_id=?", (rp_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def list_recovery_points(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("recovery_points", "created_ts DESC", limit)

    def save_assessment(self, a: dict[str, Any]) -> None:
        self._put("ransomware_assessments", "assessment_id", a["assessment_id"], {"scope_id": a["scope_id"], "posture": a["posture"], "assessed_ts": a["assessed_ts"]}, a)

    def list_assessments(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("ransomware_assessments", "assessed_ts DESC", limit)

    def save_plan(self, p: dict[str, Any]) -> None:
        self._put("recovery_plans", "plan_id", p["plan_id"], {"scope_id": p["scope_id"], "plan_hash": p["plan_hash"], "created_ts": time.time()}, p)

    def list_plans(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("recovery_plans", "created_ts DESC", limit)

    def save_restoration(self, r: dict[str, Any]) -> None:
        self._put("restoration_runs", "run_id", r["run_id"], {"plan_id": r["plan_id"], "verification_status": r["verification_status"], "duration_ms": float(r.get("duration_ms", 0.0)), "created_ts": r.get("created_ts", time.time())}, r)

    def list_restorations(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._list("restoration_runs", "created_ts DESC", limit)

    def audit(self, event_type: str, subject_id: str, detail: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("INSERT INTO backup_audit(event_type, subject_id, detail, ts) VALUES(?,?,?,?)", (event_type, subject_id, str(detail)[:1000], time.time()))

    def list_audit(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT id, event_type, subject_id, detail, ts FROM backup_audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def integrity_check(self) -> str:
        with self._lock, self._connect() as conn:
            return str(conn.execute("PRAGMA integrity_check").fetchone()[0])
