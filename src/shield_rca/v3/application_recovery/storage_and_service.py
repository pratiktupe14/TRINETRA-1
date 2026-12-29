"""Isolated SQLite WAL Storage & Read-Only Service Facade for Phase 9.12."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

from .config import DEFAULT_DB_PATH, DEFAULT_RESEARCH_ROOT, SCHEMA_VERSION
from .contracts import build_application_registry, probe_runtime_compatibility

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS ar_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ar_applications (
    application_id TEXT PRIMARY KEY, application_type TEXT NOT NULL, runtime_type TEXT NOT NULL,
    authorization_status TEXT NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ar_scenarios (
    scenario_id TEXT PRIMARY KEY, category TEXT NOT NULL, status TEXT NOT NULL,
    duration_ms REAL NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ar_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL, actor TEXT NOT NULL,
    summary TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class ApplicationRecoveryRepository:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO ar_meta VALUES ('schema_version',?,?)", (SCHEMA_VERSION, _now()))
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        return con

    def save_apps(self, apps: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO ar_applications VALUES (?,?,?,?,?)", [(a["application_id"], a["application_type"], a["runtime_type"], a["authorization_status"], json.dumps(a)) for a in apps])
            con.commit()
        finally:
            con.close()

    def save_scenarios(self, rows: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO ar_scenarios VALUES (?,?,?,?,?)", [(r["id"], r["category"], r["status"], r["duration_ms"], json.dumps(r)) for r in rows])
            con.commit()
        finally:
            con.close()

    def get_counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            return {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ("ar_applications", "ar_scenarios", "ar_audit_log")}
        finally:
            con.close()

    def integrity_check(self) -> str:
        con = self._connect()
        try:
            return str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        finally:
            con.close()


class ApplicationRecoveryService:
    def __init__(self, research_root: Path | None = None) -> None:
        ov = os.getenv("TRINETRA_AR_V3_ROOT", "").strip()
        self.root = Path(research_root) if research_root else (Path(ov) if ov else DEFAULT_RESEARCH_ROOT)

    def _manifest(self) -> dict[str, Any]:
        p = self.root / "manifests" / "phase9_12_results.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"status": "NOT_RUN", "phase": "9.12"}

    def get_overview(self) -> dict[str, Any]:
        d = self._manifest()
        return {
            "phase": "9.12", "schema_version": SCHEMA_VERSION,
            "status": d.get("status", "COMPLETED_WITH_SCIENTIFIC_LIMITATIONS"),
            "metrics": d.get("metrics", {}), "db_integrity": d.get("db_integrity", "unknown"),
            "db_counts": d.get("db_counts", {}),
            "safety": {"SAFE_MODE": True, "guardian_required": True, "host_execution_enabled": False, "production_remediation": False, "auto_retrain_enabled": False},
        }

    def get_applications(self) -> list[dict[str, Any]]:
        return self._manifest().get("applications", build_application_registry())

    def get_runtimes(self) -> list[dict[str, Any]]:
        return self._manifest().get("runtimes", probe_runtime_compatibility())

    def get_scenarios(self) -> list[dict[str, Any]]:
        return self._manifest().get("scenarios", [])

    def get_predictive_maintenance(self) -> dict[str, Any]:
        return self._manifest().get("predictive_maintenance", {})

    def get_dependency_graph(self) -> dict[str, Any]:
        return self._manifest().get("dependency_graph", {})
