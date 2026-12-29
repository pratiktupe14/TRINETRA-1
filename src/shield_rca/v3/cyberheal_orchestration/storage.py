"""Isolated SQLite WAL Storage for Phase 9.10 CyberHeal Orchestration (cyberheal.db untouched)."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from .config import DEFAULT_DB_PATH

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS cho_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cho_agents (
    agent_id TEXT PRIMARY KEY, agent_num TEXT NOT NULL, stage TEXT NOT NULL,
    authority TEXT NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cho_workflows (
    workflow_id TEXT PRIMARY KEY, scenario_id TEXT NOT NULL, kind TEXT NOT NULL,
    action TEXT NOT NULL, guardian_decision TEXT NOT NULL, final_state TEXT NOT NULL,
    verification_result TEXT, duration_ms REAL NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cho_messages (
    message_id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL REFERENCES cho_workflows(workflow_id),
    sender_agent TEXT NOT NULL, recipient_agent TEXT NOT NULL, message_type TEXT NOT NULL,
    idempotency_key TEXT UNIQUE NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cho_learning (
    learning_id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL REFERENCES cho_workflows(workflow_id),
    scenario_id TEXT NOT NULL, supervised_eligible INTEGER NOT NULL, details_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cho_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL, actor TEXT NOT NULL,
    summary TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class OrchestrationRepository:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO cho_meta VALUES ('schema_version','cho-v3.10',?)", (_now(),))
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        return con

    def save_agents(self, agents: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO cho_agents VALUES (?,?,?,?,?)", [(a["agent_id"], a["agent_num"], a["stage"], a["authority"], json.dumps(a)) for a in agents])
            con.commit()
        finally:
            con.close()

    def save_workflows(self, wfs: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO cho_workflows VALUES (?,?,?,?,?,?,?,?,?)", [(w["workflow_id"], w["scenario_id"], w["kind"], w["action"], w["guardian_decision"], w["final_state"], w.get("verification_result"), w["duration_ms"], json.dumps(w)) for w in wfs])
            con.executemany("INSERT OR REPLACE INTO cho_learning VALUES (?,?,?,?,?)", [(w["learning"]["learning_id"], w["workflow_id"], w["scenario_id"], int(w["learning"]["supervised_ground_truth_eligible"]), json.dumps(w["learning"])) for w in wfs])
            con.commit()
        finally:
            con.close()

    def save_messages(self, msgs: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR IGNORE INTO cho_messages VALUES (?,?,?,?,?,?,?)", [(m["message_id"], m["workflow_id"], m["sender_agent"], m["recipient_agent"], m["message_type"], m["idempotency_key"], json.dumps(m)) for m in msgs])
            con.commit()
        finally:
            con.close()

    def record_audit(self, action: str, actor: str, summary: str) -> None:
        con = self._connect()
        try:
            con.execute("INSERT INTO cho_audit_log (action_type, actor, summary, created_at) VALUES (?,?,?,?)", (action, actor, summary[:360], _now()))
            con.commit()
        finally:
            con.close()

    def get_counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            return {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ("cho_agents", "cho_workflows", "cho_messages", "cho_learning", "cho_audit_log")}
        finally:
            con.close()

    def integrity_check(self) -> str:
        con = self._connect()
        try:
            return str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        finally:
            con.close()
