"""Isolated SQLite WAL + Atomic Parquet Storage for Phase 9.9F (legacy cyberheal.db untouched).

Enforces CHECK constraint preventing SYNTHETIC_SIMULATED or PREDICTED outcomes from ever
being marked as OPERATIONALLY_VERIFIED recovery.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from .config import DEFAULT_PROCESSED_ROOT

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS ac_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ac_interventions (
    intervention_id TEXT PRIMARY KEY,
    episode_id TEXT NOT NULL,
    scenario_family TEXT NOT NULL,
    selected_action TEXT NOT NULL,
    evidence_class TEXT NOT NULL,
    control_group_id TEXT NOT NULL,
    provenance_hash TEXT NOT NULL,
    details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ac_outcomes (
    outcome_id TEXT PRIMARY KEY,
    intervention_id TEXT NOT NULL REFERENCES ac_interventions(intervention_id),
    episode_id TEXT NOT NULL,
    recovery_status TEXT NOT NULL,
    evidence_class TEXT NOT NULL,
    initial_health REAL NOT NULL,
    final_health REAL NOT NULL,
    recovery_duration REAL NOT NULL,
    verification_result INTEGER NOT NULL,
    rollback_required INTEGER NOT NULL,
    rollback_success INTEGER NOT NULL,
    provenance_hash TEXT NOT NULL,
    details_json TEXT NOT NULL,
    CHECK (NOT (evidence_class IN ('SYNTHETIC_SIMULATED', 'PREDICTED') AND recovery_status = 'OPERATIONALLY_VERIFIED'))
);
CREATE TABLE IF NOT EXISTS ac_model_runs (
    run_id TEXT PRIMARY KEY, arch TEXT NOT NULL, seed INTEGER NOT NULL,
    test_mae REAL NOT NULL, test_imp_pct REAL NOT NULL, unseen_mae REAL,
    checkpoint_sha256 TEXT, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ac_counterfactuals (
    cf_id TEXT PRIMARY KEY, scenario_id TEXT NOT NULL, action_id TEXT NOT NULL,
    estimated_health_gain REAL NOT NULL, evidence_class TEXT NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ac_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL, actor TEXT NOT NULL,
    summary TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class ActionWorldModelRepository:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else (DEFAULT_PROCESSED_ROOT / "trinetra_acwm_v3.sqlite")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO ac_meta VALUES ('schema_version','acwm-v3.9f',?)", (_now(),))
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        return con

    def insert_interventions(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        con = self._connect()
        try:
            con.executemany(
                "INSERT OR REPLACE INTO ac_interventions VALUES (?,?,?,?,?,?,?,?)",
                [(r["intervention_id"], r["episode_id"], r["scenario_family"], r["selected_action"], r["evidence_class"], r["control_group_id"], r["provenance_hash"], json.dumps(r)) for r in rows],
            )
            con.commit()
        finally:
            con.close()

    def insert_outcomes(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        con = self._connect()
        try:
            con.executemany(
                "INSERT OR REPLACE INTO ac_outcomes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [(o["outcome_id"], o["intervention_id"], o["episode_id"], o["recovery_status"], o["evidence_class"], o["initial_health"], o["final_health"], o["recovery_duration"], int(o["verification_result"]), int(o["rollback_required"]), int(o["rollback_success"]), o["provenance_hash"], json.dumps(o)) for o in rows],
            )
            con.commit()
        finally:
            con.close()

    def insert_model_runs(self, runs: list[dict[str, Any]]) -> None:
        if not runs:
            return
        con = self._connect()
        try:
            con.executemany(
                "INSERT OR REPLACE INTO ac_model_runs VALUES (?,?,?,?,?,?,?,?)",
                [(r["run_id"], r["arch"], r["seed"], r["test_mae"], r["test_imp_pct"], r.get("unseen_mae"), r.get("checkpoint_sha256"), json.dumps(r)) for r in runs],
            )
            con.commit()
        finally:
            con.close()

    def record_audit(self, action: str, actor: str, summary: str) -> None:
        con = self._connect()
        try:
            con.execute("INSERT INTO ac_audit_log (action_type, actor, summary, created_at) VALUES (?,?,?,?)", (action, actor, summary[:360], _now()))
            con.commit()
        finally:
            con.close()

    def get_counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            return {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ("ac_interventions", "ac_outcomes", "ac_model_runs", "ac_counterfactuals", "ac_audit_log")}
        finally:
            con.close()

    def integrity_check(self) -> str:
        con = self._connect()
        try:
            return str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        finally:
            con.close()

    def write_parquet_atomic(self, rows: list[dict[str, Any]], out_path: Path) -> int:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = out_path.with_suffix(".parquet.tmp")
        flat = [{k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in r.items()} for r in rows]
        pq.write_table(pa.Table.from_pylist(flat), str(tmp))
        tmp.replace(out_path)
        return out_path.stat().st_size
