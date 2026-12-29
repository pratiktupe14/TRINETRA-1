"""Isolated SQLite WAL research metadata store for Phase 9.7 (outside production paths)."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.anomaly_intelligence.models_config import DEFAULT_RESEARCH_ROOT, RESEARCH_SUBDIRS

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS ai_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ai_models (
    model_id TEXT PRIMARY KEY, architecture TEXT NOT NULL, family TEXT NOT NULL,
    domain TEXT NOT NULL, feature_contract TEXT NOT NULL, lifecycle_state TEXT NOT NULL,
    dataset_id TEXT, split_hash TEXT, random_seed INTEGER, hardware TEXT,
    checkpoint_sha256 TEXT, metrics_json TEXT NOT NULL, limitations TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_experiments (
    experiment_id TEXT PRIMARY KEY, code TEXT NOT NULL, name TEXT NOT NULL,
    status TEXT NOT NULL, dataset_id TEXT, record_count INTEGER NOT NULL,
    duration_ms REAL NOT NULL, details_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_splits (
    split_id TEXT PRIMARY KEY, dataset_id TEXT NOT NULL, strategy TEXT NOT NULL,
    train_count INTEGER NOT NULL, val_count INTEGER NOT NULL, test_count INTEGER NOT NULL,
    leakage_clean INTEGER NOT NULL, manifest_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_drift_reports (
    report_id TEXT PRIMARY KEY, feature_name TEXT NOT NULL, psi REAL NOT NULL,
    shift_status TEXT NOT NULL, missingness_delta REAL NOT NULL, details_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_shadow_events (
    event_id TEXT PRIMARY KEY, model_id TEXT NOT NULL, baseline_id TEXT NOT NULL,
    candidate_score REAL, baseline_score REAL, disagreement INTEGER NOT NULL,
    abstained INTEGER NOT NULL, latency_ms REAL NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_advisories (
    advisory_id TEXT PRIMARY KEY, model_id TEXT NOT NULL, domain TEXT NOT NULL,
    severity TEXT NOT NULL, guardian_required INTEGER NOT NULL,
    remediation_authorized INTEGER NOT NULL, host_execution_enabled INTEGER NOT NULL,
    production_model_modified INTEGER NOT NULL, explanation_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL,
    actor TEXT NOT NULL, summary TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_training_jobs (
    job_id TEXT PRIMARY KEY, arch TEXT NOT NULL, dataset_id TEXT NOT NULL,
    status TEXT NOT NULL, device_used TEXT NOT NULL, seed INTEGER NOT NULL,
    epochs_completed INTEGER NOT NULL, best_epoch INTEGER NOT NULL,
    best_val_loss REAL, param_changed INTEGER NOT NULL, param_delta_l2 REAL NOT NULL,
    checkpoint_sha256 TEXT, checkpoint_size_bytes INTEGER NOT NULL,
    duration_ms REAL NOT NULL, details_json TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def ensure_research_dirs(root: Path | None = None) -> Path:
    base = Path(root) if root else Path(DEFAULT_RESEARCH_ROOT)
    for sub in RESEARCH_SUBDIRS:
        (base / sub).mkdir(parents=True, exist_ok=True)
    return base


class AnomalyResearchRepository:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA synchronous=NORMAL;")
        return con

    def _init_schema(self) -> None:
        con = self._connect()
        try:
            con.executescript(SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO ai_meta VALUES ('schema_version','anomaly-research-v3.0',?)", (_now(),))
            con.commit()
        finally:
            con.close()

    def save_rows(self, table: str, cols: tuple[str, ...], rows: list[tuple[Any, ...]]) -> None:
        if not rows:
            return
        allowed = {"ai_models", "ai_experiments", "ai_splits", "ai_drift_reports", "ai_shadow_events", "ai_advisories", "ai_training_jobs"}
        if table not in allowed:
            raise ValueError(f"Disallowed table: {table}")
        ph = ",".join("?" for _ in cols)
        con = self._connect()
        try:
            con.executemany(f"INSERT OR REPLACE INTO {table} ({','.join(cols)}) VALUES ({ph})", rows)
            con.commit()
        finally:
            con.close()

    def list_rows(self, table: str, order_col: str, limit: int = 100) -> list[dict[str, Any]]:
        allowed = {"ai_models", "ai_experiments", "ai_splits", "ai_drift_reports", "ai_shadow_events", "ai_advisories", "ai_audit_log", "ai_training_jobs"}
        if table not in allowed:
            raise ValueError(f"Disallowed table: {table}")
        con = self._connect()
        try:
            rows = con.execute(f"SELECT * FROM {table} ORDER BY {order_col} DESC LIMIT ?", (max(1, min(limit, 500)),)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                for k in list(d.keys()):
                    if k.endswith("_json"):
                        d[k[:-5]] = json.loads(d.pop(k))
                out.append(d)
            return out
        finally:
            con.close()

    def record_audit(self, action_type: str, actor: str, summary: str) -> None:
        con = self._connect()
        try:
            con.execute("INSERT INTO ai_audit_log (action_type, actor, summary, created_at) VALUES (?,?,?,?)", (action_type, actor, summary[:400], _now()))
            con.commit()
        finally:
            con.close()

    def get_counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("ai_models", "ai_experiments", "ai_splits", "ai_drift_reports", "ai_shadow_events", "ai_advisories", "ai_audit_log", "ai_training_jobs")}
        finally:
            con.close()
