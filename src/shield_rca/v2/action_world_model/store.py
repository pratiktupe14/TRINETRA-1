"""Isolated WAL SQLite Store for Phase 7.8 Action-Conditioned World Model & Experience."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

DEFAULT_AWM_DB = Path("artifacts/action_world_model/action_world_model.db")
SCHEMA_VERSION = 1


class ActionWorldModelStore:
    def __init__(self, db_path: str | Path | None = None) -> None:
        env_path = os.getenv("TRINETRA_AWM_DB_PATH", "").strip()
        self.db_path = Path(db_path or env_path or DEFAULT_AWM_DB)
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
                CREATE TABLE IF NOT EXISTS twin_snapshots (
                    twin_id TEXT PRIMARY KEY,
                    ts REAL,
                    provenance TEXT,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS experiences (
                    experience_id TEXT PRIMARY KEY,
                    episode_id TEXT,
                    scenario_id TEXT,
                    action TEXT,
                    evidence_class TEXT,
                    verified_success INTEGER,
                    created_ts REAL,
                    payload_json TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_exp_ep ON experiences(episode_id);
                CREATE TABLE IF NOT EXISTS evaluations (
                    eval_id TEXT PRIMARY KEY,
                    model_id TEXT,
                    created_ts REAL,
                    payload_json TEXT
                );
                CREATE TABLE IF NOT EXISTS awm_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT,
                    subject_id TEXT,
                    detail TEXT,
                    ts REAL
                );
                """
            )
            conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES('schema_version', ?)", (str(SCHEMA_VERSION),))

    def save_twin(self, t: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO twin_snapshots VALUES(?,?,?,?)", (t["twin_id"], t["timestamp"], t["provenance"], json.dumps(t, default=str)))

    def list_twins(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM twin_snapshots ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def save_experience(self, e: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO experiences VALUES(?,?,?,?,?,?,?,?)",
                (e["experience_id"], e["episode_id"], e["scenario_id"], e["action"], e["evidence_class"], 1 if e["verified_success"] else 0, e["created_ts"], json.dumps(e, default=str)),
            )

    def list_experiences(self, limit: int = 500) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM experiences ORDER BY created_ts DESC LIMIT ?", (limit,)).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def save_evaluation(self, eval_id: str, model_id: str, payload: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO evaluations VALUES(?,?,?,?)", (eval_id, model_id, time.time(), json.dumps(payload, default=str)))

    def list_evaluations(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM evaluations ORDER BY created_ts DESC LIMIT ?", (limit,)).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def audit(self, event_type: str, subject_id: str, detail: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("INSERT INTO awm_audit(event_type, subject_id, detail, ts) VALUES(?,?,?,?)", (event_type, subject_id, str(detail)[:1000], time.time()))

    def integrity_check(self) -> str:
        with self._lock, self._connect() as conn:
            return str(conn.execute("PRAGMA integrity_check").fetchone()[0])
