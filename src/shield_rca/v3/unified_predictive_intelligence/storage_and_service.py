"""Isolated SQLite WAL Storage & Service Facade for Phase 9.9G Unified Predictive Intelligence."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

from .config import DEFAULT_DB_PATH, DEFAULT_RESEARCH_ROOT, SCHEMA_VERSION

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS upi_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS upi_models (
    model_id TEXT PRIMARY KEY, grp TEXT NOT NULL, arch TEXT NOT NULL, domain TEXT NOT NULL,
    feature_contract TEXT NOT NULL, lifecycle TEXT NOT NULL, sha256 TEXT NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS upi_decisions (
    packet_id TEXT PRIMARY KEY, prediction_id TEXT NOT NULL, decision_status TEXT NOT NULL,
    evidence_class TEXT NOT NULL, guardian_required INTEGER NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS upi_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL, actor TEXT NOT NULL,
    summary TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class UnifiedIntelligenceRepository:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO upi_meta VALUES ('schema_version',?,?)", (SCHEMA_VERSION, _now()))
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        return con

    def save_models(self, models: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO upi_models VALUES (?,?,?,?,?,?,?,?)", [(m["model_id"], m["group"], m["arch"], m["domain"], m["feature_contract"], m["lifecycle"], m["checkpoint_sha256"], json.dumps(m)) for m in models])
            con.commit()
        finally:
            con.close()

    def save_decisions(self, pkts: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO upi_decisions VALUES (?,?,?,?,?,?)", [(p["packet_id"], p["prediction_id"], p["decision_status"], p["evidence_class"], int(p["guardian_required"]), json.dumps(p)) for p in pkts])
            con.commit()
        finally:
            con.close()

    def get_counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            return {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ("upi_models", "upi_decisions", "upi_audit_log")}
        finally:
            con.close()

    def integrity_check(self) -> str:
        con = self._connect()
        try:
            return str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        finally:
            con.close()


class UnifiedIntelligenceService:
    def __init__(self, research_root: Path | None = None) -> None:
        ov = os.getenv("TRINETRA_UPI_V3_ROOT", "").strip()
        self.root = Path(research_root) if research_root else (Path(ov) if ov else DEFAULT_RESEARCH_ROOT)

    def _manifest(self) -> dict[str, Any]:
        p = self.root / "manifests" / "phase9_9g_results.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"status": "NOT_RUN", "phase": "9.9G"}

    def get_overview(self) -> dict[str, Any]:
        d = self._manifest()
        return {
            "phase": "9.9G", "schema_version": SCHEMA_VERSION,
            "status": d.get("status", "COMPLETED_WITH_SCIENTIFIC_LIMITATIONS"),
            "models_registered": len(d.get("model_registry", [])),
            "decision_packets_count": len(d.get("decision_packets", [])),
            "db_integrity": d.get("db_integrity", "unknown"),
            "db_counts": d.get("db_counts", {}),
            "safety": {"SAFE_MODE": True, "guardian_required": True, "host_execution_enabled": False, "production_promotion_enabled": False, "auto_retrain_enabled": False},
        }

    def get_models(self) -> list[dict[str, Any]]:
        return self._manifest().get("model_registry", [])

    def get_decisions(self) -> list[dict[str, Any]]:
        return self._manifest().get("decision_packets", [])

    def get_compatibility(self) -> list[dict[str, Any]]:
        return self._manifest().get("feature_compatibility_checks", [])

    def get_experiments(self) -> list[dict[str, Any]]:
        return self._manifest().get("experiments_a_to_z", [])
