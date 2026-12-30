"""Isolated SQLite WAL Storage & Service Facade for Phase 9.18.2 + 9.19 Validation Lab."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

from .config import (
    AUTO_RETRAIN_ENABLED,
    GUEST_EXECUTION_ENABLED,
    HOST_DISABLED,
    LAB_DB_PATH,
    P9182_RESEARCH_ROOT,
    P919_RESEARCH_ROOT,
    PRODUCTION_PROMOTION_ENABLED,
    SAFE_MODE,
    SCHEMA_VERSION,
)
from .dataset_v2_and_recon import build_40_figure_matrix, build_rv_reconciliation
from .fixtures_and_recovery import run_fixture_recovery_experiment
from .readiness_and_profiles import (
    build_component_reuse_matrix,
    build_guest_profiles,
    build_provider_registry,
    build_snapshot_contracts,
    evaluate_isolation_checklist,
    inspect_hardware_readiness,
    plan_guest_resources,
)

LAB_SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS lab_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lab_providers (provider_id TEXT PRIMARY KEY, installed INTEGER NOT NULL, readiness TEXT NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS guest_profiles (guest_id TEXT PRIMARY KEY, os_family TEXT NOT NULL, network_mode TEXT NOT NULL, verification_status TEXT NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS snapshot_metadata (snapshot_id TEXT PRIMARY KEY, guest_id TEXT NOT NULL, role TEXT NOT NULL, exists_flag INTEGER NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS experiment_runs (exp_id TEXT PRIMARY KEY, group_name TEXT NOT NULL, required_env TEXT NOT NULL, status TEXT NOT NULL, duration_ms REAL NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS recovery_measurements (run_id TEXT PRIMARY KEY, scenario_type TEXT NOT NULL, status TEXT NOT NULL, details_json TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS audit_events (audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL, actor TEXT NOT NULL, summary TEXT NOT NULL, created_at TEXT NOT NULL);
"""


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class LabRepository:
    def __init__(self, db_path: Path | None = None) -> None:
        ov = os.getenv("TRINETRA_LAB_DB_PATH", "").strip()
        self.db_path = Path(db_path) if db_path else (Path(ov) if ov else LAB_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(LAB_SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO lab_meta VALUES ('schema_version',?,?)", (SCHEMA_VERSION, _now_iso()))
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        return con

    def sync_inventory(self, providers: list[dict[str, Any]], guests: list[dict[str, Any]], snaps: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO lab_providers VALUES (?,?,?,?)", [(p["provider_id"], int(p["installed"]), p["readiness"], json.dumps(p)) for p in providers])
            con.executemany("INSERT OR REPLACE INTO guest_profiles VALUES (?,?,?,?,?)", [(g["guest_id"], g["os_family"], g["network_mode"], g["verification_status"], json.dumps(g)) for g in guests])
            con.executemany("INSERT OR REPLACE INTO snapshot_metadata VALUES (?,?,?,?,?)", [(s["snapshot_id"], s["guest_id"], s["role"], int(s["exists"]), json.dumps(s)) for s in snaps])
            con.commit()
        finally:
            con.close()

    def save_experiments(self, rows: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO experiment_runs VALUES (?,?,?,?,?,?)", [(r["id"], r["group"], r["required_env"], r["status"], float(r.get("duration_ms", 0.0)), json.dumps(r)) for r in rows])
            con.commit()
        finally:
            con.close()

    def list_experiments(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM experiment_runs ORDER BY exp_id").fetchall()]
        finally:
            con.close()

    def save_recovery(self, d: dict[str, Any]) -> str:
        rid = f"rec_{int(time.time() * 1000)}"
        con = self._connect()
        try:
            con.execute("INSERT INTO recovery_measurements VALUES (?,?,?,?,?)", (rid, d["scenario_type"], d["status"], json.dumps(d), time.time()))
            con.execute("INSERT INTO audit_events (action_type, actor, summary, created_at) VALUES (?,?,?,?)", ("FIXTURE_RECOVERY", "operator", f"{rid} {d['scenario_type']} -> {d['status']}", _now_iso()))
            con.commit()
        finally:
            con.close()
        return rid

    def list_recoveries(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [{"run_id": r[0], **json.loads(r[1])} for r in con.execute("SELECT run_id, details_json FROM recovery_measurements ORDER BY created_at DESC LIMIT 100").fetchall()]
        finally:
            con.close()

    def list_audit(self, limit: int = 150) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT audit_id, action_type, actor, summary, created_at FROM audit_events ORDER BY audit_id DESC LIMIT ?", (limit,)).fetchall()
            return [{"audit_id": r[0], "action_type": r[1], "actor": r[2], "summary": r[3], "created_at": r[4]} for r in rows]
        finally:
            con.close()

    def log_audit(self, action: str, actor: str, summary: str) -> None:
        con = self._connect()
        try:
            con.execute("INSERT INTO audit_events (action_type, actor, summary, created_at) VALUES (?,?,?,?)", (action, actor, summary, _now_iso()))
            con.commit()
        finally:
            con.close()

    def counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            return {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ("lab_providers", "guest_profiles", "snapshot_metadata", "experiment_runs", "recovery_measurements", "audit_events")}
        finally:
            con.close()

    def integrity_check(self) -> str:
        con = self._connect()
        try:
            return str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        finally:
            con.close()


class ValidationLabService:
    def __init__(self, *, db_path: Path | None = None) -> None:
        self.db = LabRepository(db_path=db_path)

    def _manifest(self) -> dict[str, Any]:
        p = P919_RESEARCH_ROOT / "manifests" / "phase9_19_results.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def get_overview(self) -> dict[str, Any]:
        hw = inspect_hardware_readiness()
        m = self._manifest()
        return {
            "phase": "9.18.2 + 9.19",
            "schema_version": SCHEMA_VERSION,
            "db_integrity": self.db.integrity_check(),
            "db_counts": self.db.counts(),
            "hardware": hw,
            "metrics": m.get("metrics", {}),
            "safety": {
                "SAFE_MODE": SAFE_MODE,
                "HOST_DISABLED": HOST_DISABLED,
                "GUEST_EXECUTION_ENABLED": GUEST_EXECUTION_ENABLED,
                "AUTO_RETRAIN_ENABLED": AUTO_RETRAIN_ENABLED,
                "PRODUCTION_PROMOTION_ENABLED": PRODUCTION_PROMOTION_ENABLED,
                "RESEARCH_ONLY": True,
            },
        }

    def get_providers(self) -> list[dict[str, Any]]:
        return [p.model_dump() for p in build_provider_registry()]

    def get_guests(self) -> list[dict[str, Any]]:
        hw = inspect_hardware_readiness()
        return [
            {
                **g.model_dump(),
                "isolation": evaluate_isolation_checklist(g),
                "resource_plan": plan_guest_resources(g, hw),
            }
            for g in build_guest_profiles()
        ]

    def get_snapshots(self) -> list[dict[str, Any]]:
        return [s.model_dump() for s in build_snapshot_contracts()]

    def get_reuse_matrix(self) -> list[dict[str, str]]:
        return build_component_reuse_matrix()

    def get_reconciliation_p9182(self) -> dict[str, Any]:
        return {
            "rv": build_rv_reconciliation(),
            "figure_matrix_40": build_40_figure_matrix(),
            "dataset_v2": self._manifest().get("dataset_v2", {}),
        }

    def run_fixture(self, scenario_type: str = "config_json") -> dict[str, Any]:
        allowed = {"config_json", "missing_file", "sqlite"}
        if scenario_type not in allowed:
            raise ValueError(f"Unsupported fixture scenario: {scenario_type}")
        res = run_fixture_recovery_experiment(scenario_type)
        rid = self.db.save_recovery(res)
        return {"run_id": rid, **res}
