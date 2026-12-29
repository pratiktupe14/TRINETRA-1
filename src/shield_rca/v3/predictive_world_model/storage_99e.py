"""Isolated SQLite WAL storage + Parquet writer for Phase 9.9E (legacy cyberheal.db untouched)."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

DEFAULT_99E_DB = r"D:\TRINETRA\research\v3\phase9_9\phase9_9E\trinetra_predictive_99e.sqlite"

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS pe_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS pe_warnings (
    warning_id TEXT PRIMARY KEY, model_id TEXT NOT NULL, dataset_id TEXT NOT NULL, session_id TEXT NOT NULL,
    issued_at_step INTEGER NOT NULL, forecast_horizon_steps INTEGER NOT NULL,
    risk_score REAL NOT NULL, uncertainty REAL NOT NULL, evidence_class TEXT NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pe_episodes (
    episode_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, start_idx INTEGER NOT NULL, end_idx INTEGER NOT NULL,
    duration_steps INTEGER NOT NULL, has_pre_onset_context INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS pe_calibration (
    cal_id TEXT PRIMARY KEY, model_id TEXT NOT NULL, horizon INTEGER NOT NULL,
    brier_score REAL, ece REAL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pe_twin_snapshots (
    twin_snapshot_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, model_id TEXT NOT NULL,
    issuance_step INTEGER NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pe_advisories (
    advisory_id TEXT PRIMARY KEY, warning_id TEXT NOT NULL, model_id TEXT NOT NULL,
    guardian_required INTEGER NOT NULL, remediation_authorized INTEGER NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pe_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL, actor TEXT NOT NULL,
    summary TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Predictive99ERepository:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else Path(DEFAULT_99E_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO pe_meta VALUES ('schema_version','predictive-99e-v3.0',?)", (_now(),))
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        return con

    def save_rows(self, table: str, cols: tuple[str, ...], rows: list[tuple[Any, ...]]) -> None:
        if not rows:
            return
        if table not in {"pe_warnings", "pe_episodes", "pe_calibration", "pe_twin_snapshots", "pe_advisories"}:
            raise ValueError(f"Disallowed table: {table}")
        ph = ",".join("?" for _ in cols)
        con = self._connect()
        try:
            con.executemany(f"INSERT OR REPLACE INTO {table} ({','.join(cols)}) VALUES ({ph})", rows)
            con.commit()
        finally:
            con.close()

    def record_audit(self, action: str, actor: str, summary: str) -> None:
        con = self._connect()
        try:
            con.execute("INSERT INTO pe_audit_log (action_type, actor, summary, created_at) VALUES (?,?,?,?)", (action, actor, summary[:360], _now()))
            con.commit()
        finally:
            con.close()

    def get_counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            return {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ("pe_warnings", "pe_episodes", "pe_calibration", "pe_twin_snapshots", "pe_advisories", "pe_audit_log")}
        finally:
            con.close()

    def integrity_check(self) -> str:
        con = self._connect()
        try:
            return str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        finally:
            con.close()
