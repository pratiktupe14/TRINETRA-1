"""Persistent SQLite Offline Database & Schema Migration Engine for CyberHeal / TRINETRA Phase 4.2.

Provides ACID transactional persistence, foreign-key integrity, versioned migrations,
deduplication helpers, restart recovery, and SHA-256 hash-linked audit event verification
under air-gapped 100% offline operation (SAFE_MODE=True).
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = Path("artifacts/incidents/cyberheal.db")
CURRENT_SCHEMA_VERSION = 2

GENESIS_HASH = "0" * 64


def utc_iso(ts: float | None = None) -> str:
    """Return canonical ISO-8601 UTC timestamp string."""
    t = time.time() if ts is None else float(ts)
    return datetime.fromtimestamp(t, tz=timezone.utc).isoformat()


def canonical_json(obj: Any) -> str:
    """Deterministic canonical JSON serialization used for cryptographic hashing."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def compute_dedup_key(
    host_ip: str | None,
    threat_category: str | None,
    evidence_type: str | None,
    replay_session: str | None = None,
    observation_ts: float | None = None,
    window_bucket_s: float = 300.0,
) -> str:
    """Compute stable deduplication key combining session, host, category, evidence & 5-min window."""
    t = float(observation_ts if observation_ts is not None else time.time())
    bucket = int(t // max(1.0, float(window_bucket_s)))
    raw = "|".join([
        str(replay_session or "live"),
        str(host_ip or "unknown"),
        str(threat_category or "UNKNOWN").upper(),
        str(evidence_type or "GENERAL").upper(),
        str(bucket),
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


# ---------------------------------------------------------------------------
# Versioned SQL Migrations
# ---------------------------------------------------------------------------

MIGRATION_V1_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL,
    checksum TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS incidents (
    id TEXT PRIMARY KEY,
    dedup_key TEXT,
    title TEXT NOT NULL,
    source_replay_session TEXT,
    detection_ts REAL NOT NULL,
    affected_host TEXT,
    source_ip TEXT,
    incident_type TEXT NOT NULL DEFAULT 'PREDICTIVE',
    threat_classification TEXT DEFAULT 'UNKNOWN',
    severity TEXT NOT NULL DEFAULT 'HIGH',
    risk_score REAL NOT NULL DEFAULT 0.0,
    predicted_stage TEXT DEFAULT 'NORMAL',
    status TEXT NOT NULL,
    evidence_summary_json TEXT NOT NULL DEFAULT '{}',
    model_provenance_json TEXT NOT NULL DEFAULT '{}',
    root_causes_json TEXT NOT NULL DEFAULT '[]',
    anomalies_json TEXT NOT NULL DEFAULT '[]',
    remediation_plan_json TEXT NOT NULL DEFAULT '[]',
    rollback_plan_json TEXT NOT NULL DEFAULT '[]',
    execution_results_json TEXT NOT NULL DEFAULT '[]',
    verification_report_json TEXT,
    learning_record_json TEXT,
    trace_id TEXT,
    approval_id TEXT,
    final_outcome TEXT,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    created_ts REAL NOT NULL,
    updated_ts REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS incident_evidence (
    evidence_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    evidence_type TEXT NOT NULL,
    source TEXT NOT NULL,
    observation_ts REAL NOT NULL,
    evidence_value_json TEXT NOT NULL DEFAULT '{}',
    feature_info_json TEXT NOT NULL DEFAULT '{}',
    polarity TEXT NOT NULL DEFAULT 'SUPPORTING'
        CHECK (polarity IN ('SUPPORTING', 'CONFLICTING', 'MISSING', 'CONTEXT')),
    provenance TEXT NOT NULL,
    evidence_class TEXT NOT NULL DEFAULT 'MODEL_INDICATOR'
        CHECK (evidence_class IN ('DIRECT_OBSERVATION', 'MODEL_INDICATOR', 'HEURISTIC', 'HISTORICAL_RESEARCH')),
    availability TEXT NOT NULL DEFAULT 'AVAILABLE',
    integrity_hash TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS agent_executions (
    execution_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    step_order INTEGER NOT NULL DEFAULT 0,
    input_ref_json TEXT NOT NULL DEFAULT '{}',
    output_ref_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL,
    started_ts REAL NOT NULL,
    ended_ts REAL,
    duration_ms REAL DEFAULT 0.0,
    retry_attempt INTEGER NOT NULL DEFAULT 0,
    decision_reason TEXT,
    error_info TEXT,
    created_at_utc TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS response_proposals (
    proposal_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    action_type TEXT NOT NULL,
    target_asset TEXT NOT NULL,
    supporting_evidence_json TEXT NOT NULL DEFAULT '[]',
    diagnosis_ref TEXT,
    objective TEXT NOT NULL DEFAULT '',
    expected_effect TEXT NOT NULL DEFAULT '',
    prerequisites_json TEXT NOT NULL DEFAULT '[]',
    potential_impact TEXT NOT NULL DEFAULT '',
    blast_radius_json TEXT NOT NULL DEFAULT '{}',
    reversibility TEXT NOT NULL DEFAULT 'REVERSIBLE',
    approval_required INTEGER NOT NULL DEFAULT 1,
    simulation_params_json TEXT NOT NULL DEFAULT '{}',
    verification_criteria_json TEXT NOT NULL DEFAULT '{}',
    rollback_conditions_json TEXT NOT NULL DEFAULT '[]',
    selection_rationale TEXT DEFAULT '',
    rejected_alternatives_json TEXT NOT NULL DEFAULT '[]',
    proposal_version INTEGER NOT NULL DEFAULT 1,
    proposal_hash TEXT NOT NULL,
    created_ts REAL NOT NULL,
    expires_ts REAL NOT NULL,
    proposal_status TEXT NOT NULL DEFAULT 'PROPOSED',
    created_at_utc TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS guardian_decisions (
    decision_id TEXT PRIMARY KEY,
    proposal_id TEXT,
    incident_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    check_results_json TEXT NOT NULL DEFAULT '{}',
    protected_asset_status TEXT NOT NULL DEFAULT 'UNKNOWN',
    safety_evaluation TEXT NOT NULL,
    approval_required INTEGER NOT NULL DEFAULT 1,
    final_decision TEXT NOT NULL,
    blocking_reason TEXT,
    explanation TEXT NOT NULL DEFAULT '',
    evaluated_ts REAL NOT NULL,
    created_at_utc TEXT NOT NULL,
    FOREIGN KEY (proposal_id) REFERENCES response_proposals(proposal_id) ON DELETE CASCADE,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS human_approvals (
    approval_id TEXT PRIMARY KEY,
    proposal_id TEXT,
    incident_id TEXT NOT NULL,
    proposal_version INTEGER NOT NULL DEFAULT 1,
    proposal_hash TEXT NOT NULL,
    target_ip TEXT NOT NULL DEFAULT '',
    action_summary_json TEXT NOT NULL DEFAULT '[]',
    rollback_plan_json TEXT NOT NULL DEFAULT '[]',
    guardian_assessment_json TEXT NOT NULL DEFAULT '{}',
    reasons_json TEXT NOT NULL DEFAULT '[]',
    blocking_reasons_json TEXT NOT NULL DEFAULT '[]',
    authorized_actor TEXT,
    environment_scope TEXT NOT NULL DEFAULT 'LOCAL_SAFE_SIMULATION',
    decision TEXT NOT NULL DEFAULT 'PENDING',
    decision_reason TEXT,
    decided_ts REAL,
    created_ts REAL NOT NULL,
    expires_ts REAL NOT NULL,
    authorization_status TEXT NOT NULL DEFAULT 'PENDING',
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS response_executions (
    execution_id TEXT PRIMARY KEY,
    proposal_id TEXT,
    incident_id TEXT NOT NULL,
    approval_id TEXT,
    idempotency_key TEXT UNIQUE,
    simulation_status TEXT NOT NULL,
    simulated_action TEXT NOT NULL,
    simulated_target TEXT NOT NULL,
    state_before_json TEXT NOT NULL DEFAULT '{}',
    state_after_json TEXT NOT NULL DEFAULT '{}',
    rollback_state_json TEXT,
    started_ts REAL NOT NULL,
    ended_ts REAL,
    execution_outcome TEXT NOT NULL DEFAULT '',
    error_info TEXT,
    rollback_eligible INTEGER NOT NULL DEFAULT 1,
    rolled_back INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS verification_records (
    verification_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    execution_id TEXT,
    expected_outcome_json TEXT NOT NULL DEFAULT '{}',
    observed_sim_outcome_json TEXT NOT NULL DEFAULT '{}',
    verification_evidence_json TEXT NOT NULL DEFAULT '{}',
    threat_reduction_ratio REAL NOT NULL DEFAULT 0.0,
    residual_risk REAL NOT NULL DEFAULT 1.0,
    verification_status TEXT NOT NULL,
    historical_traffic_separated INTEGER NOT NULL DEFAULT 1,
    remaining_uncertainty TEXT DEFAULT '',
    verified_ts REAL NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    incident_id TEXT,
    event_category TEXT NOT NULL,
    actor_or_component TEXT NOT NULL,
    event_ts REAL NOT NULL,
    event_at_utc TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    prev_event_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reflective_learning_records (
    record_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    trace_id TEXT,
    incident_type TEXT NOT NULL DEFAULT 'PREDICTIVE',
    detection_outcome TEXT,
    diagnosis_outcome TEXT,
    proposed_response TEXT,
    guardian_decision TEXT,
    simulation_outcome TEXT,
    verification_outcome TEXT,
    identified_weakness TEXT,
    suggested_improvement TEXT,
    review_status TEXT NOT NULL DEFAULT 'PENDING_REVIEW'
        CHECK (review_status IN ('PENDING_REVIEW', 'ACCEPTED_FOR_RESEARCH', 'REJECTED', 'INSUFFICIENT_EVIDENCE')),
    full_record_json TEXT NOT NULL,
    created_ts REAL NOT NULL,
    updated_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS replay_sessions (
    session_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    dataset_provenance_json TEXT NOT NULL DEFAULT '{}',
    replay_config_json TEXT NOT NULL DEFAULT '{}',
    started_ts REAL NOT NULL,
    ended_ts REAL,
    replay_status TEXT NOT NULL,
    packets_total INTEGER NOT NULL DEFAULT 0,
    windows_total INTEGER NOT NULL DEFAULT 0,
    related_incidents_json TEXT NOT NULL DEFAULT '[]'
);
"""

MIGRATION_V2_SQL = """
CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
CREATE INDEX IF NOT EXISTS idx_incidents_host ON incidents(affected_host);
CREATE INDEX IF NOT EXISTS idx_incidents_dedup ON incidents(dedup_key);
CREATE INDEX IF NOT EXISTS idx_incidents_created ON incidents(created_ts DESC);
CREATE INDEX IF NOT EXISTS idx_evidence_inc ON incident_evidence(incident_id);
CREATE INDEX IF NOT EXISTS idx_agent_exec_inc ON agent_executions(incident_id, started_ts);
CREATE INDEX IF NOT EXISTS idx_proposals_inc ON response_proposals(incident_id, proposal_version DESC);
CREATE INDEX IF NOT EXISTS idx_guardian_inc ON guardian_decisions(incident_id, evaluated_ts DESC);
CREATE INDEX IF NOT EXISTS idx_approvals_inc ON human_approvals(incident_id, authorization_status);
CREATE INDEX IF NOT EXISTS idx_exec_inc ON response_executions(incident_id, started_ts DESC);
CREATE INDEX IF NOT EXISTS idx_verif_inc ON verification_records(incident_id, verified_ts DESC);
CREATE INDEX IF NOT EXISTS idx_audit_inc ON audit_events(incident_id, seq DESC);
CREATE INDEX IF NOT EXISTS idx_rlm_review ON reflective_learning_records(review_status, created_ts DESC);
"""

MIGRATIONS: list[tuple[int, str, str]] = [
    (1, "initial_cyberheal_11_table_schema", MIGRATION_V1_SQL),
    (2, "cyberheal_performance_indexes", MIGRATION_V2_SQL),
]


class CyberHealDatabase:
    """Thread-safe offline SQLite storage layer with versioned migrations and hash-linked audit."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        resolved = db_path or os.getenv("TRINETRA_DB_PATH", "").strip() or DEFAULT_DB_PATH
        self.db_path = Path(resolved)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._apply_migrations()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Thread-safe atomic SQLite transaction with automatic commit/rollback."""
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                yield conn
                conn.execute("COMMIT;")
            except Exception:
                try:
                    conn.execute("ROLLBACK;")
                except Exception:
                    pass
                raise
            finally:
                conn.close()

    def query_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(sql, params).fetchall()
                return [dict(r) for r in rows]
            finally:
                conn.close()

    def query_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        rows = self.query_all(sql, params)
        return rows[0] if rows else None

    def _apply_migrations(self) -> None:
        with self.transaction() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version INTEGER PRIMARY KEY, name TEXT NOT NULL, "
                "applied_at TEXT NOT NULL, checksum TEXT NOT NULL);"
            )
            applied = {
                int(r["version"])
                for r in conn.execute("SELECT version FROM schema_migrations;").fetchall()
            }
            for ver, name, sql in MIGRATIONS:
                if ver in applied:
                    continue
                for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
                    conn.execute(stmt)
                chk = hashlib.sha256(sql.encode("utf-8")).hexdigest()
                conn.execute(
                    "INSERT INTO schema_migrations (version, name, applied_at, checksum) VALUES (?, ?, ?, ?)",
                    (ver, name, utc_iso(), chk),
                )
                logger.info("Applied SQLite migration v%d (%s) to %s", ver, name, self.db_path)
            for idx_sql in (
                "CREATE INDEX IF NOT EXISTS idx_incidents_status_updated ON incidents(status, updated_ts DESC);",
                "CREATE INDEX IF NOT EXISTS idx_incidents_severity ON incidents(severity);",
                "CREATE INDEX IF NOT EXISTS idx_incidents_updated ON incidents(updated_ts DESC);",
            ):
                conn.execute(idx_sql)

    def get_schema_info(self) -> dict[str, Any]:
        with self._lock:
            conn = self._connect()
            try:
                rows = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT version, name, applied_at, checksum FROM schema_migrations ORDER BY version;"
                    ).fetchall()
                ]
                counts: dict[str, int] = {}
                for tbl in (
                    "incidents",
                    "incident_evidence",
                    "agent_executions",
                    "response_proposals",
                    "guardian_decisions",
                    "human_approvals",
                    "response_executions",
                    "verification_records",
                    "audit_events",
                    "reflective_learning_records",
                    "replay_sessions",
                ):
                    r = conn.execute(f"SELECT COUNT(*) AS cnt FROM {tbl};").fetchone()
                    counts[tbl] = int(r["cnt"]) if r else 0
            finally:
                conn.close()
        return {
            "db_path": str(self.db_path).replace("\\", "/"),
            "db_exists": self.db_path.is_file(),
            "db_size_bytes": self.db_path.stat().st_size if self.db_path.is_file() else 0,
            "current_version": rows[-1]["version"] if rows else 0,
            "migrations": rows,
            "table_counts": counts,
        }

    def query_incidents_filtered(
        self,
        *,
        status_filter: str | None = None,
        severity: str | None = None,
        target_ip: str | None = None,
        session_id: str | None = None,
        date_from: float | None = None,
        date_to: float | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Indexed SQLite filter pushdown returning matching raw incident rows."""
        clauses: list[str] = []
        params: list[Any] = []
        if status_filter and status_filter.upper() != "ALL":
            clauses.append("UPPER(status) = ?")
            params.append(status_filter.strip().upper())
        if severity and severity.upper() != "ALL":
            clauses.append("UPPER(severity) = ?")
            params.append(severity.strip().upper())
        if target_ip:
            clauses.append("affected_host = ?")
            params.append(target_ip.strip())
        if session_id:
            clauses.append("(source_replay_session = ? OR json_extract(evidence_summary_json, '$.replay_session_id') = ?)")
            params.extend([session_id.strip(), session_id.strip()])
        if date_from is not None:
            clauses.append("created_ts >= ?")
            params.append(float(date_from))
        if date_to is not None:
            clauses.append("created_ts <= ?")
            params.append(float(date_to))
        if search and search.strip():
            like_pat = f"%{search.strip().lower()}%"
            clauses.append(
                "(LOWER(id) LIKE ? OR LOWER(title) LIKE ? OR LOWER(COALESCE(affected_host,'')) LIKE ? "
                "OR LOWER(COALESCE(source_ip,'')) LIKE ? OR LOWER(COALESCE(predicted_stage,'')) LIKE ? "
                "OR LOWER(severity) LIKE ? OR LOWER(status) LIKE ? OR LOWER(COALESCE(evidence_summary_json,'')) LIKE ?)"
            )
            params.extend([like_pat] * 8)

        where_sql = f"WHERE {' AND '.join(clauses)} " if clauses else ""
        sql = f"SELECT * FROM incidents {where_sql}ORDER BY created_ts DESC LIMIT ?;"
        params.append(int(max(1, min(limit, 1000))))
        return self.query_all(sql, tuple(params))

    # -----------------------------------------------------------------------
    # Hash-Linked Audit Events
    # -----------------------------------------------------------------------

    @staticmethod
    def _compute_audit_hash(
        prev_hash: str,
        event_id: str,
        incident_id: str | None,
        category: str,
        actor: str,
        event_at_utc: str,
        payload_json_str: str,
    ) -> str:
        preimage = "|".join([
            prev_hash,
            event_id,
            incident_id or "",
            category,
            actor,
            event_at_utc,
            payload_json_str,
        ])
        return hashlib.sha256(preimage.encode("utf-8")).hexdigest()

    def append_audit_event(
        self,
        incident_id: str | None,
        event_category: str,
        actor_or_component: str,
        payload: dict[str, Any] | None = None,
        event_id: str | None = None,
        event_ts: float | None = None,
    ) -> dict[str, Any]:
        """Append a cryptographically hash-linked audit record cleanly inside a transaction."""
        eid = event_id or f"EVT-{uuid.uuid4().hex[:12].upper()}"
        ts = float(event_ts if event_ts is not None else time.time())
        ts_utc = utc_iso(ts)
        payload_str = canonical_json(payload or {})

        with self.transaction() as conn:
            existing = conn.execute(
                "SELECT event_id, incident_id, event_category, actor_or_component, event_ts, event_at_utc, payload_json, prev_event_hash, event_hash "
                "FROM audit_events WHERE event_id = ?;",
                (eid,),
            ).fetchone()
            if existing is not None:
                return dict(existing)

            last = conn.execute(
                "SELECT event_hash FROM audit_events ORDER BY seq DESC LIMIT 1;"
            ).fetchone()
            prev_hash = str(last["event_hash"]) if last else GENESIS_HASH
            ev_hash = self._compute_audit_hash(
                prev_hash, eid, incident_id, event_category, actor_or_component, ts_utc, payload_str
            )
            conn.execute(
                """
                INSERT INTO audit_events (
                    event_id, incident_id, event_category, actor_or_component,
                    event_ts, event_at_utc, payload_json, prev_event_hash, event_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (eid, incident_id, event_category, actor_or_component, ts, ts_utc, payload_str, prev_hash, ev_hash),
            )
        return {
            "event_id": eid,
            "incident_id": incident_id,
            "event_category": event_category,
            "actor_or_component": actor_or_component,
            "event_ts": ts,
            "event_at_utc": ts_utc,
            "payload": payload or {},
            "prev_event_hash": prev_hash,
            "event_hash": ev_hash,
        }

    def verify_audit_chain(self) -> dict[str, Any]:
        """Verify full SHA-256 hash chain integrity across all audit_events rows."""
        rows = self.query_all("SELECT * FROM audit_events ORDER BY seq ASC;")
        expected_prev = GENESIS_HASH
        expected_seq = 1
        tampered: list[dict[str, Any]] = []
        missing_seq_gaps: list[int] = []

        for r in rows:
            seq = int(r["seq"])
            if seq != expected_seq:
                missing_seq_gaps.append(expected_seq)
                tampered.append({"seq": seq, "event_id": r["event_id"], "issue": "SEQUENCE_GAP_MISSING_RECORD"})
            expected_seq = seq + 1

            if r["prev_event_hash"] != expected_prev:
                tampered.append({
                    "seq": seq,
                    "event_id": r["event_id"],
                    "issue": "BROKEN_PREV_HASH_LINK",
                    "expected_prev": expected_prev,
                    "actual_prev": r["prev_event_hash"],
                })

            try:
                norm_payload = canonical_json(json.loads(r["payload_json"]))
            except Exception:
                norm_payload = str(r["payload_json"])
            recomputed = self._compute_audit_hash(
                r["prev_event_hash"],
                r["event_id"],
                r["incident_id"],
                r["event_category"],
                r["actor_or_component"],
                r["event_at_utc"],
                norm_payload,
            )
            if recomputed != r["event_hash"]:
                # Also allow raw payload_json string hash fallback if canonical matched original insert
                raw_recomputed = self._compute_audit_hash(
                    r["prev_event_hash"],
                    r["event_id"],
                    r["incident_id"],
                    r["event_category"],
                    r["actor_or_component"],
                    r["event_at_utc"],
                    r["payload_json"],
                )
                if raw_recomputed != r["event_hash"]:
                    tampered.append({
                        "seq": seq,
                        "event_id": r["event_id"],
                        "issue": "MODIFIED_PAYLOAD_OR_HASH_MISMATCH",
                        "expected_hash": recomputed,
                        "stored_hash": r["event_hash"],
                    })
            expected_prev = r["event_hash"]

        return {
            "total_events": len(rows),
            "chain_valid": len(tampered) == 0,
            "anomalies_detected": len(tampered),
            "tampered_records": tampered[:50],
            "missing_sequence_numbers": missing_seq_gaps[:50],
            "tail_hash": expected_prev,
            "guarantee_scope": "Local SHA-256 hash-linked SQLite audit log (detects post-hoc row modifications, broken links, and deleted sequences).",
        }

    # -----------------------------------------------------------------------
    # Entity Persistence Operations
    # -----------------------------------------------------------------------

    def find_active_by_dedup_key(self, dedup_key: str) -> dict[str, Any] | None:
        terminal = (
            "RESOLVED",
            "RESOLVED_SIMULATED",
            "REJECTED",
            "REJECTED_BY_HUMAN",
            "BLOCKED_BY_GUARDIAN",
            "ROLLED_BACK_SIMULATED",
            "ROLLED_BACK_LAB_ISOLATED",
            "CLOSED_WITH_LIMITATIONS",
            "SUPPRESSED",
            "ESCALATED",
            "ESCALATED_FINAL",
            "INTERRUPTED_BY_RESTART",
            "APPROVAL_EXPIRED",
            "SIMULATION_FAILED",
            "VERIFICATION_FAILED",
            "VERIFICATION_INCONCLUSIVE",
        )
        placeholders = ",".join("?" for _ in terminal)
        return self.query_one(
            f"SELECT * FROM incidents WHERE dedup_key = ? AND status NOT IN ({placeholders}) ORDER BY created_ts DESC LIMIT 1;",
            (dedup_key, *terminal),
        )

    def upsert_incident(self, inc_dict: dict[str, Any], dedup_key: str | None = None, source_session: str | None = None) -> None:
        now_ts = float(inc_dict.get("updated_at") or time.time())
        created_ts = float(inc_dict.get("created_at") or now_ts)
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO incidents (
                    id, dedup_key, title, source_replay_session, detection_ts,
                    affected_host, source_ip, incident_type, threat_classification,
                    severity, risk_score, predicted_stage, status,
                    evidence_summary_json, model_provenance_json,
                    root_causes_json, anomalies_json, remediation_plan_json,
                    rollback_plan_json, execution_results_json,
                    verification_report_json, learning_record_json,
                    trace_id, approval_id, final_outcome,
                    created_at_utc, updated_at_utc, created_ts, updated_ts
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    dedup_key = COALESCE(excluded.dedup_key, incidents.dedup_key),
                    source_replay_session = COALESCE(excluded.source_replay_session, incidents.source_replay_session),
                    affected_host = COALESCE(excluded.affected_host, incidents.affected_host),
                    source_ip = COALESCE(excluded.source_ip, incidents.source_ip),
                    threat_classification = COALESCE(excluded.threat_classification, incidents.threat_classification),
                    trace_id = COALESCE(excluded.trace_id, incidents.trace_id),
                    status = excluded.status,
                    severity = excluded.severity,
                    risk_score = excluded.risk_score,
                    predicted_stage = excluded.predicted_stage,
                    evidence_summary_json = excluded.evidence_summary_json,
                    model_provenance_json = excluded.model_provenance_json,
                    root_causes_json = excluded.root_causes_json,
                    anomalies_json = excluded.anomalies_json,
                    remediation_plan_json = excluded.remediation_plan_json,
                    rollback_plan_json = excluded.rollback_plan_json,
                    execution_results_json = excluded.execution_results_json,
                    verification_report_json = excluded.verification_report_json,
                    learning_record_json = excluded.learning_record_json,
                    approval_id = excluded.approval_id,
                    final_outcome = excluded.final_outcome,
                    updated_at_utc = excluded.updated_at_utc,
                    updated_ts = excluded.updated_ts;
                """,
                (
                    inc_dict["id"],
                    dedup_key or inc_dict.get("dedup_key"),
                    inc_dict["title"],
                    source_session or inc_dict.get("source_replay_session"),
                    created_ts,
                    inc_dict.get("target_ip"),
                    inc_dict.get("source_ip"),
                    inc_dict.get("incident_type", "PREDICTIVE"),
                    inc_dict.get("predicted_stage", "UNKNOWN"),
                    inc_dict.get("severity", "HIGH"),
                    float(inc_dict.get("risk_score", 0.0)),
                    inc_dict.get("predicted_stage", "NORMAL"),
                    inc_dict["status"],
                    canonical_json(inc_dict.get("evidence_summary", {})),
                    canonical_json(inc_dict.get("model_provenance", {})),
                    canonical_json(inc_dict.get("root_causes", [])),
                    canonical_json(inc_dict.get("anomalies", [])),
                    canonical_json(inc_dict.get("remediation_plan", [])),
                    canonical_json(inc_dict.get("rollback_plan", [])),
                    canonical_json(inc_dict.get("execution_results", [])),
                    canonical_json(inc_dict.get("verification_report")) if inc_dict.get("verification_report") is not None else None,
                    canonical_json(inc_dict.get("learning_record")) if inc_dict.get("learning_record") is not None else None,
                    inc_dict.get("trace_id"),
                    inc_dict.get("approval_id"),
                    inc_dict.get("final_outcome"),
                    utc_iso(created_ts),
                    utc_iso(now_ts),
                    created_ts,
                    now_ts,
                ),
            )

    def add_evidence(
        self,
        incident_id: str,
        evidence_type: str,
        source: str,
        value: Any,
        provenance: str,
        polarity: str = "SUPPORTING",
        evidence_class: str = "MODEL_INDICATOR",
        feature_info: dict[str, Any] | None = None,
        observation_ts: float | None = None,
        availability: str = "AVAILABLE",
        evidence_id: str | None = None,
    ) -> dict[str, Any]:
        eid = evidence_id or f"EV-{uuid.uuid4().hex[:10].upper()}"
        obs_ts = float(observation_ts if observation_ts is not None else time.time())
        val_json = canonical_json(value)
        feat_json = canonical_json(feature_info or {})
        integ = hashlib.sha256(f"{incident_id}|{evidence_type}|{source}|{obs_ts}|{val_json}".encode("utf-8")).hexdigest()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO incident_evidence (
                    evidence_id, incident_id, evidence_type, source, observation_ts,
                    evidence_value_json, feature_info_json, polarity, provenance,
                    evidence_class, availability, integrity_hash, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    eid, incident_id, evidence_type, source, obs_ts,
                    val_json, feat_json, polarity, provenance,
                    evidence_class, availability, integ, utc_iso(obs_ts),
                ),
            )
        return {"evidence_id": eid, "incident_id": incident_id, "integrity_hash": integ}

    def record_agent_execution(
        self,
        incident_id: str,
        agent_id: str,
        status: str,
        step_order: int = 0,
        input_ref: dict[str, Any] | None = None,
        output_ref: dict[str, Any] | None = None,
        started_ts: float | None = None,
        ended_ts: float | None = None,
        retry_attempt: int = 0,
        decision_reason: str | None = None,
        error_info: str | None = None,
        execution_id: str | None = None,
    ) -> str:
        ex_id = execution_id or f"AEX-{uuid.uuid4().hex[:10].upper()}"
        s_ts = float(started_ts if started_ts is not None else time.time())
        e_ts = float(ended_ts if ended_ts is not None else time.time())
        dur_ms = max(0.0, (e_ts - s_ts) * 1000.0)
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO agent_executions (
                    execution_id, incident_id, agent_id, step_order,
                    input_ref_json, output_ref_json, status, started_ts,
                    ended_ts, duration_ms, retry_attempt, decision_reason,
                    error_info, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    ex_id, incident_id, agent_id, step_order,
                    canonical_json(input_ref or {}), canonical_json(output_ref or {}),
                    status, s_ts, e_ts, round(dur_ms, 3), retry_attempt,
                    decision_reason, error_info, utc_iso(s_ts),
                ),
            )
        return ex_id

    def save_proposal(self, prop: dict[str, Any]) -> None:
        c_ts = float(prop.get("created_ts") or time.time())
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO response_proposals (
                    proposal_id, incident_id, action_type, target_asset,
                    supporting_evidence_json, diagnosis_ref, objective, expected_effect,
                    prerequisites_json, potential_impact, blast_radius_json,
                    reversibility, approval_required, simulation_params_json,
                    verification_criteria_json, rollback_conditions_json,
                    selection_rationale, rejected_alternatives_json,
                    proposal_version, proposal_hash, created_ts, expires_ts,
                    proposal_status, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    prop["proposal_id"], prop["incident_id"], prop["action_type"], prop["target_asset"],
                    canonical_json(prop.get("supporting_evidence", [])),
                    prop.get("diagnosis_ref"),
                    prop.get("objective", ""),
                    prop.get("expected_effect", ""),
                    canonical_json(prop.get("prerequisites", [])),
                    prop.get("potential_impact", ""),
                    canonical_json(prop.get("blast_radius", {})),
                    prop.get("reversibility", "REVERSIBLE"),
                    1 if prop.get("approval_required", True) else 0,
                    canonical_json(prop.get("simulation_params", {})),
                    canonical_json(prop.get("verification_criteria", {})),
                    canonical_json(prop.get("rollback_conditions", [])),
                    prop.get("selection_rationale", ""),
                    canonical_json(prop.get("rejected_alternatives", [])),
                    int(prop.get("proposal_version", 1)),
                    prop["proposal_hash"],
                    c_ts,
                    float(prop.get("expires_ts", c_ts + 900.0)),
                    prop.get("proposal_status", "PROPOSED"),
                    utc_iso(c_ts),
                ),
            )

    def save_guardian_decision(self, gdec: dict[str, Any]) -> None:
        ev_ts = float(gdec.get("evaluated_ts") or time.time())
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO guardian_decisions (
                    decision_id, proposal_id, incident_id, policy_version,
                    check_results_json, protected_asset_status, safety_evaluation,
                    approval_required, final_decision, blocking_reason, explanation,
                    evaluated_ts, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    gdec["decision_id"], gdec.get("proposal_id"), gdec["incident_id"],
                    gdec.get("policy_version", "4.2.0"),
                    canonical_json(gdec.get("check_results", {})),
                    gdec.get("protected_asset_status", "UNKNOWN"),
                    gdec.get("safety_evaluation", "UNKNOWN"),
                    1 if gdec.get("approval_required", True) else 0,
                    gdec["final_decision"],
                    gdec.get("blocking_reason"),
                    gdec.get("explanation", ""),
                    ev_ts, utc_iso(ev_ts),
                ),
            )

    def upsert_approval(self, appr: dict[str, Any]) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO human_approvals (
                    approval_id, proposal_id, incident_id, proposal_version,
                    proposal_hash, target_ip, action_summary_json, rollback_plan_json,
                    guardian_assessment_json, reasons_json, blocking_reasons_json,
                    authorized_actor, environment_scope, decision, decision_reason,
                    decided_ts, created_ts, expires_ts, authorization_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    appr["id"], appr.get("proposal_id"), appr["incident_id"],
                    int(appr.get("plan_version", 1)), appr["plan_hash"], appr.get("target_ip", ""),
                    canonical_json(appr.get("proposed_actions", [])),
                    canonical_json(appr.get("rollback_plan", [])),
                    canonical_json(appr.get("guardian_assessment", {})),
                    canonical_json(appr.get("reasons", [])),
                    canonical_json(appr.get("blocking_reasons", [])),
                    appr.get("decided_by"),
                    "LOCAL_SAFE_SIMULATION",
                    appr.get("status", "PENDING"),
                    appr.get("decision_reason"),
                    appr.get("decided_at"),
                    float(appr.get("created_at") or time.time()),
                    float(appr.get("expires_at") or (time.time() + 900.0)),
                    appr.get("status", "PENDING"),
                ),
            )

    def transition_approval_status_atomic(
        self,
        approval_id: str,
        *,
        expected_status: str,
        new_status: str,
        authorized_actor: str | None = None,
        decision_reason: str | None = None,
        decided_ts: float | None = None,
    ) -> bool:
        """Atomically transition approval status in SQLite only if currently in expected_status."""
        with self.transaction() as conn:
            cur = conn.execute(
                """
                UPDATE human_approvals
                SET authorization_status = ?,
                    decision = ?,
                    authorized_actor = COALESCE(?, authorized_actor),
                    decision_reason = COALESCE(?, decision_reason),
                    decided_ts = COALESCE(?, decided_ts)
                WHERE approval_id = ? AND authorization_status = ?;
                """,
                (
                    new_status,
                    new_status,
                    authorized_actor,
                    decision_reason,
                    decided_ts,
                    approval_id,
                    expected_status,
                ),
            )
            return cur.rowcount == 1

    def save_response_execution(self, rec: dict[str, Any]) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO response_executions (
                    execution_id, proposal_id, incident_id, approval_id,
                    idempotency_key, simulation_status, simulated_action, simulated_target,
                    state_before_json, state_after_json, rollback_state_json,
                    started_ts, ended_ts, execution_outcome, error_info,
                    rollback_eligible, rolled_back
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(execution_id) DO UPDATE SET
                    simulation_status = excluded.simulation_status,
                    state_after_json = excluded.state_after_json,
                    rollback_state_json = excluded.rollback_state_json,
                    ended_ts = excluded.ended_ts,
                    execution_outcome = excluded.execution_outcome,
                    error_info = excluded.error_info,
                    rolled_back = excluded.rolled_back;
                """,
                (
                    rec["execution_id"], rec.get("proposal_id"), rec["incident_id"],
                    rec.get("approval_id"), rec.get("idempotency_key"),
                    rec["simulation_status"], rec["simulated_action"], rec["simulated_target"],
                    canonical_json(rec.get("state_before", {})),
                    canonical_json(rec.get("state_after", {})),
                    canonical_json(rec.get("rollback_state")) if rec.get("rollback_state") is not None else None,
                    float(rec.get("started_ts") or time.time()),
                    rec.get("ended_ts"),
                    rec.get("execution_outcome", ""),
                    rec.get("error_info"),
                    1 if rec.get("rollback_eligible", True) else 0,
                    1 if rec.get("rolled_back", False) else 0,
                ),
            )

    def get_execution_by_idempotency_key(self, idempotency_key: str) -> dict[str, Any] | None:
        return self.query_one(
            "SELECT * FROM response_executions WHERE idempotency_key = ?;",
            (idempotency_key,),
        )

    def save_verification_record(self, ver: dict[str, Any]) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO verification_records (
                    verification_id, incident_id, execution_id,
                    expected_outcome_json, observed_sim_outcome_json,
                    verification_evidence_json, threat_reduction_ratio,
                    residual_risk, verification_status, historical_traffic_separated,
                    remaining_uncertainty, verified_ts
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    ver["verification_id"], ver["incident_id"], ver.get("execution_id"),
                    canonical_json(ver.get("expected_outcome", {})),
                    canonical_json(ver.get("observed_sim_outcome", {})),
                    canonical_json(ver.get("verification_evidence", {})),
                    float(ver.get("threat_reduction_ratio", 0.0)),
                    float(ver.get("residual_risk", 1.0)),
                    ver["verification_status"],
                    1,
                    ver.get("remaining_uncertainty", ""),
                    float(ver.get("verified_ts") or time.time()),
                ),
            )

    def save_rlm_record(self, rec_dict: dict[str, Any], review_status: str = "PENDING_REVIEW") -> None:
        c_ts = float(rec_dict.get("timestamp") or time.time())
        refl = rec_dict.get("reflection") or {}
        act = rec_dict.get("action") or {}
        ver = rec_dict.get("verification") or {}
        trig = rec_dict.get("trigger") or {}
        outc = rec_dict.get("outcome") or {}
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO reflective_learning_records (
                    record_id, incident_id, trace_id, incident_type,
                    detection_outcome, diagnosis_outcome, proposed_response,
                    guardian_decision, simulation_outcome, verification_outcome,
                    identified_weakness, suggested_improvement, review_status,
                    full_record_json, created_ts, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(record_id) DO UPDATE SET
                    review_status = excluded.review_status,
                    updated_at_utc = excluded.updated_at_utc;
                """,
                (
                    rec_dict["record_id"],
                    rec_dict["incident_id"],
                    rec_dict.get("trace_id"),
                    rec_dict.get("incident_type", "PREDICTIVE"),
                    trig.get("decision"),
                    refl.get("prediction_quality"),
                    act.get("action_type"),
                    act.get("status"),
                    act.get("execution_mode"),
                    ver.get("status"),
                    outc.get("failure_reason") or "None reported",
                    ", ".join(refl.get("recommendations", [])),
                    review_status,
                    canonical_json(rec_dict),
                    c_ts,
                    utc_iso(),
                ),
            )

    def update_rlm_review_status(self, record_id: str, new_status: str) -> bool:
        allowed = {"PENDING_REVIEW", "ACCEPTED_FOR_RESEARCH", "REJECTED", "INSUFFICIENT_EVIDENCE"}
        if new_status not in allowed:
            raise ValueError(f"Invalid RLM review_status '{new_status}'. Must be in {sorted(allowed)}")
        with self.transaction() as conn:
            cur = conn.execute(
                "UPDATE reflective_learning_records SET review_status = ?, updated_at_utc = ? WHERE record_id = ?;",
                (new_status, utc_iso(), record_id),
            )
            return cur.rowcount > 0

    def upsert_replay_session(self, session: dict[str, Any]) -> None:
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO replay_sessions (
                    session_id, dataset_id, dataset_provenance_json, replay_config_json,
                    started_ts, ended_ts, replay_status, packets_total, windows_total, related_incidents_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    session["session_id"], session["dataset_id"],
                    canonical_json(session.get("dataset_provenance", {})),
                    canonical_json(session.get("replay_config", {})),
                    float(session.get("started_ts") or time.time()),
                    session.get("ended_ts"),
                    session.get("replay_status", "RUNNING"),
                    int(session.get("packets_total", 0)),
                    int(session.get("windows_total", 0)),
                    canonical_json(session.get("related_incidents", [])),
                ),
            )

    def recover_in_flight_after_restart(self) -> list[str]:
        """Safely transition any interrupted workflow/simulation runs upon process restart."""
        in_flight = (
            "INVESTIGATING",
            "DIAGNOSED",
            "RESPONSE_PLANNED",
            "GUARDIAN_REVIEW",
            "SIMULATION_RUNNING",
            "REMEDIATING",
            "VERIFYING",
            "ROLLBACK_PENDING",
        )
        placeholders = ",".join("?" for _ in in_flight)
        rows = self.query_all(f"SELECT id, status FROM incidents WHERE status IN ({placeholders});", in_flight)
        recovered_ids: list[str] = []
        for r in rows:
            inc_id = r["id"]
            with self.transaction() as conn:
                conn.execute(
                    "UPDATE incidents SET status = ?, final_outcome = ?, updated_at_utc = ?, updated_ts = ? WHERE id = ?;",
                    ("INTERRUPTED_BY_RESTART", f"Recovered on startup from in-flight state {r['status']}", utc_iso(), time.time(), inc_id),
                )
            self.append_audit_event(
                incident_id=inc_id,
                event_category="RESTART_RECOVERY",
                actor_or_component="CyberHealDatabase",
                payload={"previous_status": r["status"], "recovered_status": "INTERRUPTED_BY_RESTART"},
            )
            recovered_ids.append(inc_id)
        return recovered_ids

    def run_integrity_check(self) -> dict[str, Any]:
        """Run read-only SQLite PRAGMA integrity_check without mutating rows."""
        with self._lock:
            conn = self._connect()
            try:
                res = conn.execute("PRAGMA integrity_check;").fetchone()
                msg = str(res[0]) if res else "unknown"
                return {"integrity_ok": msg.lower() == "ok", "integrity_check": msg}
            finally:
                conn.close()

    def create_backup(self, backup_path: Path | str) -> Path:
        """Create a consistent SQLite hot backup using sqlite3.Connection.backup."""
        dest = Path(backup_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp_dest = dest.with_suffix(dest.suffix + ".tmp")
        with self._lock:
            src_conn = self._connect()
            dst_conn = sqlite3.connect(str(tmp_dest))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()
            os.replace(tmp_dest, dest)
        return dest

    def verify_backup_integrity(self, backup_path: Path | str) -> dict[str, Any]:
        """Verify SQLite PRAGMA integrity_check, schema version, and hash-chain validity of a backup file."""
        bp = Path(backup_path)
        if not bp.is_file():
            return {"valid": False, "error": f"Backup file not found: {bp}"}
        conn = sqlite3.connect(str(bp), timeout=10.0)
        try:
            integ = conn.execute("PRAGMA integrity_check;").fetchone()
            integrity_ok = bool(integ and str(integ[0]).lower() == "ok")
        finally:
            conn.close()
        bdb = CyberHealDatabase(bp)
        schema = bdb.get_schema_info()
        chain = bdb.verify_audit_chain()
        return {
            "valid": bool(integrity_ok and schema.get("current_version", 0) >= 2 and chain.get("chain_valid")),
            "integrity_check": "ok" if integrity_ok else str(integ),
            "schema_version": schema.get("current_version", 0),
            "table_counts": schema.get("table_counts", {}),
            "audit_chain": chain,
            "backup_size_bytes": bp.stat().st_size,
        }

    def restore_from_backup(self, backup_path: Path | str) -> dict[str, Any]:
        """Validate backup integrity and restore DB using SQLite online backup API safely."""
        verification = self.verify_backup_integrity(backup_path)
        if not verification.get("valid"):
            raise ValueError(f"Refusing restore from corrupted or invalid backup: {verification}")
        bp = Path(backup_path)
        with self._lock:
            safety_backup = self.db_path.with_suffix(".pre_restore.bak")
            if self.db_path.is_file():
                self.create_backup(safety_backup)
            src_conn = sqlite3.connect(str(bp), timeout=15.0)
            dst_conn = self._connect()
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()
        return {"restored_from": str(bp), "verification": self.verify_backup_integrity(self.db_path)}

    def import_legacy_json(self, json_path: Path | str, rlm_jsonl_path: Path | str | None = None) -> dict[str, int]:
        """Idempotently migrate existing JSON incidents, approvals, logs & RLM JSONL into SQLite."""
        imported = {"incidents": 0, "approvals": 0, "audit_events": 0, "rlm_records": 0}
        jp = Path(json_path)
        if jp.is_file():
            data = json.loads(jp.read_text(encoding="utf-8"))
            for inc_d in (data.get("incidents") or {}).values():
                if not self.query_one("SELECT id FROM incidents WHERE id = ?;", (inc_d["id"],)):
                    self.upsert_incident(inc_d)
                    imported["incidents"] += 1
                    for idx, lg in enumerate(inc_d.get("logs") or []):
                        self.record_agent_execution(
                            incident_id=inc_d["id"],
                            agent_id=lg.get("agent", "System"),
                            status="COMPLETED",
                            step_order=idx,
                            started_ts=lg.get("timestamp"),
                            ended_ts=lg.get("timestamp"),
                            decision_reason=lg.get("message"),
                            execution_id=lg.get("id") or f"MIG-{inc_d['id']}-{idx}",
                        )
            for app_d in (data.get("approvals") or {}).values():
                if not self.query_one("SELECT approval_id FROM human_approvals WHERE approval_id = ?;", (app_d["id"],)):
                    if self.query_one("SELECT id FROM incidents WHERE id = ?;", (app_d["incident_id"],)):
                        self.upsert_approval(app_d)
                        imported["approvals"] += 1
            for aud in data.get("audit_logs") or []:
                eid = aud.get("id")
                if eid and not self.query_one("SELECT event_id FROM audit_events WHERE event_id = ?;", (eid,)):
                    self.append_audit_event(
                        incident_id=aud.get("incident_id"),
                        event_category=aud.get("action", "LEGACY_AUDIT"),
                        actor_or_component=aud.get("actor", "System"),
                        payload=aud.get("details", {}),
                        event_id=eid,
                        event_ts=aud.get("timestamp"),
                    )
                    imported["audit_events"] += 1

        if rlm_jsonl_path and Path(rlm_jsonl_path).is_file():
            for line in Path(rlm_jsonl_path).read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                    if not self.query_one("SELECT record_id FROM reflective_learning_records WHERE record_id = ?;", (rec["record_id"],)):
                        self.save_rlm_record(rec)
                        imported["rlm_records"] += 1
                except Exception:
                    continue
        return imported
