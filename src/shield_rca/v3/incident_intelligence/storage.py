"""Isolated SQLite WAL storage for TRINETRA v3.0 Phase 9.8 Incident Intelligence.

Strictly separate from legacy operational cyberheal.db.
Enforces foreign keys, unique idempotency constraints, explicit connection cleanup,
transactional integrity, and WAL journaling.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from shield_rca.v3.incident_intelligence.config import DEFAULT_DB_PATH, SCHEMA_VERSION
from shield_rca.v3.incident_intelligence.evidence_contracts import utc_now_iso

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS ii_meta (
    meta_key TEXT PRIMARY KEY,
    meta_value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ii_evidence (
    evidence_id TEXT PRIMARY KEY,
    idempotency_key TEXT NOT NULL UNIQUE,
    source_domain TEXT NOT NULL,
    source_namespace TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_event_id TEXT NOT NULL,
    observed_at_num REAL,
    observed_at_utc TEXT,
    ingested_at_utc TEXT NOT NULL,
    timestamp_precision TEXT NOT NULL,
    evidence_class TEXT NOT NULL,
    severity TEXT NOT NULL,
    confidence REAL NOT NULL,
    evidence_quality TEXT NOT NULL,
    entity_refs_json TEXT NOT NULL,
    summary TEXT NOT NULL,
    integrity_sha256 TEXT NOT NULL,
    record_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ii_ev_ns_ts ON ii_evidence(source_namespace, observed_at_num);
CREATE INDEX IF NOT EXISTS idx_ii_ev_dom ON ii_evidence(source_domain);
CREATE TABLE IF NOT EXISTS ii_dedup_log (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    idempotency_key TEXT NOT NULL,
    evidence_id TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ii_entity_associations (
    association_id TEXT PRIMARY KEY,
    entity_a TEXT NOT NULL,
    entity_b TEXT NOT NULL,
    namespace_a TEXT NOT NULL,
    namespace_b TEXT NOT NULL,
    status TEXT NOT NULL,
    confidence REAL NOT NULL,
    justification TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ii_correlations (
    correlation_id TEXT PRIMARY KEY,
    source_namespace TEXT NOT NULL,
    entity_ref TEXT NOT NULL,
    evidence_a_id TEXT NOT NULL,
    evidence_b_id TEXT NOT NULL,
    window_key TEXT NOT NULL,
    outcome TEXT NOT NULL,
    confidence REAL NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ii_incidents (
    incident_id TEXT PRIMARY KEY,
    incident_version INTEGER NOT NULL,
    source_namespace TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    state TEXT NOT NULL,
    severity TEXT NOT NULL,
    priority TEXT NOT NULL,
    confidence REAL NOT NULL,
    evidence_completeness REAL NOT NULL,
    envelope_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ii_incident_lifecycle (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id TEXT NOT NULL,
    from_state TEXT NOT NULL,
    to_state TEXT NOT NULL,
    operator_id TEXT NOT NULL,
    rationale TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES ii_incidents(incident_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS ii_hypotheses (
    hypothesis_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    category TEXT NOT NULL,
    status TEXT NOT NULL,
    confidence REAL NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES ii_incidents(incident_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS ii_response_plans (
    plan_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    guardian_required INTEGER NOT NULL,
    remediation_authorized INTEGER NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES ii_incidents(incident_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS ii_twin_snapshots (
    twin_snapshot_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    incident_version INTEGER NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ii_replay_runs (
    replay_id TEXT PRIMARY KEY,
    namespace TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    records_processed INTEGER NOT NULL,
    duplicates_suppressed INTEGER NOT NULL,
    incidents_created INTEGER NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ii_reflective_learning (
    learning_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    outcome TEXT NOT NULL,
    auto_retrain_enabled INTEGER NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ii_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    action_type TEXT NOT NULL,
    actor TEXT NOT NULL,
    summary TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ii_export_log (
    export_id TEXT PRIMARY KEY,
    export_format TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    redacted INTEGER NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class IncidentIntelligenceRepository:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else Path(DEFAULT_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA synchronous=NORMAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        return con

    def _init_schema(self) -> None:
        con = self._connect()
        try:
            con.executescript(SCHEMA_SQL)
            con.execute(
                "INSERT OR IGNORE INTO ii_meta (meta_key, meta_value, updated_at) VALUES (?, ?, ?)",
                ("schema_version", SCHEMA_VERSION, utc_now_iso()),
            )
            con.commit()
        finally:
            con.close()

    def insert_evidence_idempotent(self, ev_dict: dict[str, Any], idempotency_key: str) -> tuple[bool, str]:
        con = self._connect()
        try:
            cur = con.execute(
                """INSERT OR IGNORE INTO ii_evidence (
                    evidence_id, idempotency_key, source_domain, source_namespace, source_system,
                    source_event_id, observed_at_num, observed_at_utc, ingested_at_utc,
                    timestamp_precision, evidence_class, severity, confidence, evidence_quality,
                    entity_refs_json, summary, integrity_sha256, record_json
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    ev_dict["evidence_id"], idempotency_key, ev_dict["source_domain"],
                    ev_dict["source_namespace"], ev_dict["source_system"], ev_dict["source_event_id"],
                    ev_dict["observed_at_num"], ev_dict["observed_at_utc"], ev_dict["ingested_at_utc"],
                    ev_dict["timestamp_precision"], ev_dict["evidence_class"], ev_dict["severity"],
                    ev_dict["confidence"], ev_dict["evidence_quality"],
                    json.dumps(ev_dict["entity_refs"]), ev_dict["summary"],
                    ev_dict["integrity_sha256"], json.dumps(ev_dict),
                ),
            )
            inserted = cur.rowcount == 1
            decision = "ACCEPTED_NEW" if inserted else "EXACT_DUPLICATE"
            con.execute(
                "INSERT INTO ii_dedup_log (idempotency_key, evidence_id, decision, reason, created_at) VALUES (?,?,?,?,?)",
                (idempotency_key, ev_dict["evidence_id"], decision, "UNIQUE idempotency_key enforced", utc_now_iso()),
            )
            con.commit()
            return inserted, decision
        finally:
            con.close()

    def save_incident(self, inc: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                """INSERT OR REPLACE INTO ii_incidents (
                    incident_id, incident_version, source_namespace, title, category, state,
                    severity, priority, confidence, evidence_completeness, envelope_json, created_at, updated_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    inc["incident_id"], inc["incident_version"], inc["source_namespace"],
                    inc["title"], inc["category"], inc["state"], inc["severity"], inc["priority"],
                    inc["confidence"], inc["evidence_completeness"], json.dumps(inc),
                    inc["created_at"], inc["updated_at"],
                ),
            )
            con.commit()
        finally:
            con.close()

    def save_generic(self, table: str, cols: tuple[str, ...], rows: list[tuple[Any, ...]]) -> None:
        if not rows:
            return
        allowed = {
            "ii_entity_associations", "ii_correlations", "ii_incident_lifecycle",
            "ii_hypotheses", "ii_response_plans", "ii_twin_snapshots",
            "ii_replay_runs", "ii_reflective_learning", "ii_export_log",
        }
        if table not in allowed:
            raise ValueError(f"Disallowed table: {table}")
        ph = ",".join("?" for _ in cols)
        con = self._connect()
        try:
            con.executemany(f"INSERT OR REPLACE INTO {table} ({','.join(cols)}) VALUES ({ph})", rows)
            con.commit()
        finally:
            con.close()

    def list_table(self, table: str, order_col: str, *, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        allowed = {
            "ii_evidence", "ii_dedup_log", "ii_entity_associations", "ii_correlations",
            "ii_incidents", "ii_incident_lifecycle", "ii_hypotheses", "ii_response_plans",
            "ii_twin_snapshots", "ii_replay_runs", "ii_reflective_learning", "ii_audit_log", "ii_export_log",
        }
        if table not in allowed:
            raise ValueError(f"Disallowed table: {table}")
        con = self._connect()
        try:
            rows = con.execute(
                f"SELECT * FROM {table} ORDER BY {order_col} DESC LIMIT ? OFFSET ?",
                (max(1, min(limit, 500)), max(0, offset)),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                for k in list(d.keys()):
                    if k.endswith("_json"):
                        try:
                            d[k[:-5]] = json.loads(d.pop(k))
                        except Exception:
                            d[k[:-5]] = d.pop(k)
                out.append(d)
            return out
        finally:
            con.close()

    def get_incident(self, incident_id: str) -> dict[str, Any] | None:
        con = self._connect()
        try:
            row = con.execute("SELECT envelope_json FROM ii_incidents WHERE incident_id=?", (incident_id,)).fetchone()
            return json.loads(row[0]) if row else None
        finally:
            con.close()

    def get_evidence_by_ids(self, ev_ids: list[str]) -> list[dict[str, Any]]:
        if not ev_ids:
            return []
        ph = ",".join("?" for _ in ev_ids)
        con = self._connect()
        try:
            rows = con.execute(f"SELECT record_json FROM ii_evidence WHERE evidence_id IN ({ph})", ev_ids).fetchall()
            return [json.loads(r[0]) for r in rows]
        finally:
            con.close()

    def get_lifecycle(self, incident_id: str) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT * FROM ii_incident_lifecycle WHERE incident_id=? ORDER BY id ASC", (incident_id,)).fetchall()
            return [dict(r) for r in rows]
        finally:
            con.close()

    def record_audit(self, action_type: str, actor: str, summary: str) -> None:
        con = self._connect()
        try:
            con.execute(
                "INSERT INTO ii_audit_log (action_type, actor, summary, created_at) VALUES (?,?,?,?)",
                (action_type, actor, summary[:400], utc_now_iso()),
            )
            con.commit()
        finally:
            con.close()

    def get_counts(self) -> dict[str, int]:
        tables = (
            "ii_evidence", "ii_dedup_log", "ii_entity_associations", "ii_correlations",
            "ii_incidents", "ii_hypotheses", "ii_response_plans", "ii_twin_snapshots",
            "ii_replay_runs", "ii_reflective_learning", "ii_audit_log", "ii_export_log",
        )
        con = self._connect()
        try:
            return {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in tables}
        finally:
            con.close()

    def integrity_check(self) -> str:
        con = self._connect()
        try:
            return str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        finally:
            con.close()
