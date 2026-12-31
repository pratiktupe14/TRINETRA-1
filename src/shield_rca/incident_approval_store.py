"""Incident and Approval Lifecycle Store for TRINETRA / CyberHeal AI (Phase 4.2).

Backed by transactional offline SQLite (`artifacts/incidents/cyberheal.db` via CyberHealDatabase)
plus backwards-compatible local JSON persistence (`incident_store.json`) and optional Supabase mirror.
Supports:
- Strict finite-state machine lifecycle validation (backward compatible with legacy statuses).
- Transactional incident deduplication with evidence preservation.
- Full CyberHeal entity persistence: incidents, evidence, agent executions, response proposals,
  Guardian decisions, human approvals, simulated executions, verification records, hash-linked audit,
  RLM records, and replay sessions.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from .cyberheal_db import CyberHealDatabase, compute_dedup_key

logger = logging.getLogger(__name__)

ARTIFACTS_DIR = Path("artifacts/incidents")
# Note: directory creation is deferred until IncidentApprovalStore.__init__ so
# importing this module never creates artifacts/ inside read-only install dirs.


class ApprovalStatus(str, Enum):
    """Lifecycle status of a human-in-the-loop approval request."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    CANCELLED = "CANCELLED"
    INVALIDATED = "INVALIDATED"


class IncidentStatus(str, Enum):
    """Validated operational & simulation lifecycle states of a CyberHeal incident."""

    # Canonical Phase 4.2 states
    DETECTED = "DETECTED"
    TRIAGED = "TRIAGED"
    INVESTIGATING = "INVESTIGATING"
    DIAGNOSED = "DIAGNOSED"
    RESPONSE_PLANNED = "RESPONSE_PLANNED"
    GUARDIAN_REVIEW = "GUARDIAN_REVIEW"
    APPROVAL_PENDING = "APPROVAL_PENDING"
    APPROVED = "APPROVED"
    SIMULATION_RUNNING = "SIMULATION_RUNNING"
    VERIFYING = "VERIFYING"
    RESOLVED_SIMULATED = "RESOLVED_SIMULATED"

    # Alternative / safety / terminal outcomes
    OBSERVATION_ONLY = "OBSERVATION_ONLY"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    BLOCKED_BY_GUARDIAN = "BLOCKED_BY_GUARDIAN"
    REJECTED_BY_HUMAN = "REJECTED_BY_HUMAN"
    APPROVAL_EXPIRED = "APPROVAL_EXPIRED"
    SIMULATION_FAILED = "SIMULATION_FAILED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    VERIFICATION_INCONCLUSIVE = "VERIFICATION_INCONCLUSIVE"
    ROLLBACK_PENDING = "ROLLBACK_PENDING"
    ROLLED_BACK_SIMULATED = "ROLLED_BACK_SIMULATED"
    CLOSED_WITH_LIMITATIONS = "CLOSED_WITH_LIMITATIONS"
    INTERRUPTED_BY_RESTART = "INTERRUPTED_BY_RESTART"

    # Legacy backward-compatible aliases expected by existing API/tests/UI
    OPEN = "OPEN"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    REMEDIATING = "REMEDIATING"
    RESOLVED = "RESOLVED"
    ESCALATED = "ESCALATED"
    REJECTED = "REJECTED"
    SUPPRESSED = "SUPPRESSED"


# Explicit allowed state transitions preventing unsafe jumps (e.g. unverified -> resolved)
ALLOWED_INCIDENT_TRANSITIONS: dict[str, set[str]] = {
    "DETECTED": {"TRIAGED", "INVESTIGATING", "OBSERVATION_ONLY", "INSUFFICIENT_EVIDENCE", "PENDING_APPROVAL", "OPEN", "SUPPRESSED"},
    "OPEN": {"TRIAGED", "INVESTIGATING", "DIAGNOSED", "RESPONSE_PLANNED", "PENDING_APPROVAL", "APPROVAL_PENDING", "OBSERVATION_ONLY", "SUPPRESSED", "ESCALATED"},
    "TRIAGED": {"INVESTIGATING", "DIAGNOSED", "OBSERVATION_ONLY", "INSUFFICIENT_EVIDENCE", "ESCALATED"},
    "INVESTIGATING": {"DIAGNOSED", "RESPONSE_PLANNED", "GUARDIAN_REVIEW", "PENDING_APPROVAL", "APPROVAL_PENDING", "REMEDIATING", "SIMULATION_RUNNING", "OBSERVATION_ONLY", "INSUFFICIENT_EVIDENCE", "BLOCKED_BY_GUARDIAN", "ESCALATED"},
    "DIAGNOSED": {"RESPONSE_PLANNED", "GUARDIAN_REVIEW", "INSUFFICIENT_EVIDENCE", "OBSERVATION_ONLY", "CLOSED_WITH_LIMITATIONS", "ESCALATED"},
    "RESPONSE_PLANNED": {"GUARDIAN_REVIEW", "BLOCKED_BY_GUARDIAN", "APPROVAL_PENDING", "PENDING_APPROVAL", "APPROVED", "REMEDIATING", "SIMULATION_RUNNING", "ESCALATED"},
    "GUARDIAN_REVIEW": {"APPROVAL_PENDING", "PENDING_APPROVAL", "APPROVED", "BLOCKED_BY_GUARDIAN", "INSUFFICIENT_EVIDENCE", "REJECTED", "REJECTED_BY_HUMAN", "ESCALATED"},
    "APPROVAL_PENDING": {"APPROVED", "REMEDIATING", "SIMULATION_RUNNING", "REJECTED", "REJECTED_BY_HUMAN", "APPROVAL_EXPIRED", "BLOCKED_BY_GUARDIAN", "OPEN", "ESCALATED"},
    "PENDING_APPROVAL": {"APPROVED", "REMEDIATING", "SIMULATION_RUNNING", "REJECTED", "REJECTED_BY_HUMAN", "APPROVAL_EXPIRED", "BLOCKED_BY_GUARDIAN", "OPEN", "ESCALATED"},
    "APPROVED": {"SIMULATION_RUNNING", "REMEDIATING", "SIMULATION_FAILED", "BLOCKED_BY_GUARDIAN", "APPROVAL_EXPIRED", "ESCALATED"},
    "SIMULATION_RUNNING": {"VERIFYING", "SIMULATION_FAILED", "ROLLBACK_PENDING", "INTERRUPTED_BY_RESTART", "ESCALATED"},
    "REMEDIATING": {"VERIFYING", "SIMULATION_RUNNING", "SIMULATION_FAILED", "ROLLBACK_PENDING", "INTERRUPTED_BY_RESTART", "ESCALATED"},
    "VERIFYING": {"RESOLVED", "RESOLVED_SIMULATED", "VERIFICATION_FAILED", "VERIFICATION_INCONCLUSIVE", "ROLLBACK_PENDING", "CLOSED_WITH_LIMITATIONS", "ESCALATED", "INTERRUPTED_BY_RESTART"},
    "SIMULATION_FAILED": {"ROLLBACK_PENDING", "ROLLED_BACK_SIMULATED", "CLOSED_WITH_LIMITATIONS", "ESCALATED", "INVESTIGATING"},
    "VERIFICATION_FAILED": {"ROLLBACK_PENDING", "ROLLED_BACK_SIMULATED", "CLOSED_WITH_LIMITATIONS", "ESCALATED", "INVESTIGATING", "RESPONSE_PLANNED"},
    "VERIFICATION_INCONCLUSIVE": {"ROLLBACK_PENDING", "ROLLED_BACK_SIMULATED", "CLOSED_WITH_LIMITATIONS", "ESCALATED"},
    "ROLLBACK_PENDING": {"ROLLED_BACK_SIMULATED", "CLOSED_WITH_LIMITATIONS", "ESCALATED", "INTERRUPTED_BY_RESTART"},
    "INTERRUPTED_BY_RESTART": {"INVESTIGATING", "ROLLBACK_PENDING", "CLOSED_WITH_LIMITATIONS", "ESCALATED"},
    "ESCALATED": {"INVESTIGATING", "CLOSED_WITH_LIMITATIONS", "ROLLBACK_PENDING", "ROLLED_BACK_SIMULATED", "REJECTED", "REJECTED_BY_HUMAN"},
    "BLOCKED_BY_GUARDIAN": {"CLOSED_WITH_LIMITATIONS", "INVESTIGATING", "ESCALATED"},
    "REJECTED": {"CLOSED_WITH_LIMITATIONS"},
    "REJECTED_BY_HUMAN": {"CLOSED_WITH_LIMITATIONS"},
    "APPROVAL_EXPIRED": {"RESPONSE_PLANNED", "CLOSED_WITH_LIMITATIONS", "ESCALATED"},
    "RESOLVED": {"ROLLBACK_PENDING"},
    "RESOLVED_SIMULATED": {"ROLLBACK_PENDING"},
    "ROLLED_BACK_SIMULATED": {"CLOSED_WITH_LIMITATIONS"},
    "OBSERVATION_ONLY": {"INVESTIGATING", "CLOSED_WITH_LIMITATIONS"},
    "INSUFFICIENT_EVIDENCE": {"INVESTIGATING", "CLOSED_WITH_LIMITATIONS"},
    "CLOSED_WITH_LIMITATIONS": set(),
    "SUPPRESSED": set(),
}


class InvalidIncidentTransitionError(ValueError):
    """Raised when an invalid incident lifecycle state transition is attempted."""


def validate_incident_transition(old_status: IncidentStatus | str, new_status: IncidentStatus | str) -> None:
    old_val = old_status.value if isinstance(old_status, IncidentStatus) else str(old_status)
    new_val = new_status.value if isinstance(new_status, IncidentStatus) else str(new_status)
    if old_val == new_val:
        return
    allowed = ALLOWED_INCIDENT_TRANSITIONS.get(old_val, set())
    if new_val not in allowed:
        raise InvalidIncidentTransitionError(
            f"Invalid incident status transition: {old_val} -> {new_val} (allowed: {sorted(allowed)})"
        )


def compute_plan_hash(remediation_plan: list[dict[str, Any]]) -> str:
    """Compute deterministic SHA-256 fingerprint for a remediation plan."""
    canonical_repr = json.dumps(remediation_plan, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical_repr.encode("utf-8")).hexdigest()


@dataclass
class AuditLogEntry:
    """Single immutable hash-linked audit trail entry."""

    id: str
    incident_id: str
    timestamp: float
    actor: str
    action: str
    details: dict[str, Any]
    plan_hash: str | None = None
    event_hash: str | None = None
    prev_event_hash: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ApprovalRecord:
    """Complete record of a human authorization request for an incident remediation plan."""

    id: str
    incident_id: str
    plan_hash: str
    plan_version: int
    proposed_actions: list[dict[str, Any]]
    rollback_plan: list[dict[str, Any]]
    risk_score: float
    predicted_stage: str
    target_ip: str
    guardian_assessment: dict[str, Any]
    reasons: list[str]
    blocking_reasons: list[str]
    created_at: float
    expires_at: float
    status: ApprovalStatus = ApprovalStatus.PENDING
    decided_by: str | None = None
    decided_at: float | None = None
    decision_reason: str | None = None
    proposal_id: str | None = None

    @property
    def is_expired(self) -> bool:
        return self.status == ApprovalStatus.PENDING and time.time() > self.expires_at

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        data["is_expired"] = self.is_expired
        return data


@dataclass
class IncidentRecord:
    """Full persistent representation of a TRINETRA/CyberHeal incident."""

    id: str
    title: str
    severity: str
    status: IncidentStatus
    incident_type: str
    created_at: float
    updated_at: float
    source_ip: str | None = None
    target_ip: str | None = None
    trace_id: str | None = None
    risk_score: float = 0.0
    predicted_stage: str = "NORMAL"
    anomalies: list[dict[str, Any]] = field(default_factory=list)
    root_causes: list[dict[str, Any]] = field(default_factory=list)
    remediation_plan: list[dict[str, Any]] = field(default_factory=list)
    rollback_plan: list[dict[str, Any]] = field(default_factory=list)
    execution_results: list[dict[str, Any]] = field(default_factory=list)
    verification_report: dict[str, Any] | None = None
    learning_record: dict[str, Any] | None = None
    approval_id: str | None = None
    logs: list[dict[str, Any]] = field(default_factory=list)
    dedup_key: str | None = None
    source_replay_session: str | None = None
    evidence_summary: dict[str, Any] = field(default_factory=dict)
    model_provenance: dict[str, Any] = field(default_factory=dict)
    final_outcome: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


class IncidentApprovalStore:
    """Thread-safe SQLite + JSON dual-persisted repository for incidents, approvals, and audit trails."""

    _instance: IncidentApprovalStore | None = None
    _singleton_lock = threading.Lock()

    def __init__(
        self,
        persistence_file: Path | None = None,
        db_path: Path | None = None,
    ) -> None:
        env_json = os.getenv("TRINETRA_INCIDENT_STORE_JSON")
        env_db = os.getenv("TRINETRA_DB_PATH")
        self.persistence_file = (
            Path(persistence_file)
            if persistence_file
            else (
                Path(env_json)
                if env_json
                else (
                    Path(env_db).with_suffix(".json")
                    if env_db
                    else (ARTIFACTS_DIR / "incident_store.json")
                )
            )
        )
        self.persistence_file.parent.mkdir(parents=True, exist_ok=True)
        resolved_db = (
            Path(db_path)
            if db_path
            else (
                Path(env_db)
                if (persistence_file is None and env_db)
                else (
                    self.persistence_file.with_suffix(".db")
                    if persistence_file is not None
                    else (ARTIFACTS_DIR / "cyberheal.db")
                )
            )
        )
        self.db = CyberHealDatabase(resolved_db)
        self._lock = threading.RLock()
        self._last_disk_save_ts: float = 0.0
        self._incidents: dict[str, IncidentRecord] = {}
        self._approvals: dict[str, ApprovalRecord] = {}
        self._audit_logs: list[AuditLogEntry] = []

        # Import legacy JSON / RLM JSONL idempotently only from paired isolated or default paths
        rlm_default_raw = os.getenv("TRINETRA_RLM_PATH", "").strip()
        if rlm_default_raw:
            rlm_default = Path(rlm_default_raw) if persistence_file is None else None
        elif env_db and persistence_file is None:
            rlm_default = resolved_db.with_name("learning_records.jsonl")
        else:
            rlm_default = Path("artifacts/rlm/learning_records.jsonl") if persistence_file is None else None
        self.db.import_legacy_json(self.persistence_file, rlm_jsonl_path=rlm_default)
        recovered = self.db.recover_in_flight_after_restart()
        if recovered:
            logger.warning("Recovered %d in-flight incident(s) after restart: %s", len(recovered), recovered)
        self._load_state()

    @classmethod
    def get_instance(cls) -> IncidentApprovalStore:
        with cls._singleton_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    # -----------------------------------------------------------------------
    # Incident CRUD & Deduplication
    # -----------------------------------------------------------------------

    def create_incident(
        self,
        incident_id: str,
        title: str,
        severity: str = "HIGH",
        incident_type: str = "PREDICTIVE",
        source_ip: str | None = None,
        target_ip: str | None = None,
        trace_id: str | None = None,
        risk_score: float = 0.0,
        predicted_stage: str = "NORMAL",
        status: IncidentStatus = IncidentStatus.OPEN,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
        source_replay_session: str | None = None,
        dedup_key: str | None = None,
        model_provenance: dict[str, Any] | None = None,
    ) -> IncidentRecord:
        """Create and persist a new incident record in SQLite + JSON."""
        now = time.time()
        computed_dedup = dedup_key or compute_dedup_key(
            host_ip=target_ip,
            threat_category=predicted_stage,
            evidence_type=incident_type,
            replay_session=source_replay_session,
            observation_ts=now,
        )
        ev_summary: dict[str, Any] = {}
        if description:
            ev_summary["description"] = description
        if metadata:
            ev_summary["metadata"] = dict(metadata)

        with self._lock:
            record = IncidentRecord(
                id=incident_id,
                title=title,
                severity=severity,
                status=status,
                incident_type=incident_type,
                created_at=now,
                updated_at=now,
                source_ip=source_ip,
                target_ip=target_ip,
                trace_id=trace_id,
                risk_score=float(risk_score),
                predicted_stage=predicted_stage,
                dedup_key=computed_dedup,
                source_replay_session=source_replay_session,
                evidence_summary=ev_summary,
                model_provenance=dict(model_provenance or {}),
            )
            self._incidents[incident_id] = record
            self.db.upsert_incident(record.to_dict(), dedup_key=computed_dedup, source_session=source_replay_session)
            self._record_audit_log(
                incident_id=incident_id,
                actor="System",
                action="INCIDENT_CREATED",
                details={
                    "title": title,
                    "severity": severity,
                    "incident_type": incident_type,
                    "status": status.value,
                    "target_ip": target_ip,
                    "dedup_key": computed_dedup,
                },
            )
            self._save_to_disk()
            self._sync_supabase_incident(record)
            return record

    def create_or_correlate_incident(
        self,
        *,
        host_ip: str,
        threat_category: str,
        evidence_type: str,
        title: str,
        severity: str = "HIGH",
        incident_type: str = "PREDICTIVE",
        risk_score: float = 0.0,
        source_ip: str | None = None,
        replay_session: str | None = None,
        observation_ts: float | None = None,
        evidence_payload: dict[str, Any] | None = None,
        provenance: str = "CyberHealIntake",
        evidence_class: str = "MODEL_INDICATOR",
        initial_status: IncidentStatus = IncidentStatus.DETECTED,
    ) -> tuple[IncidentRecord, bool]:
        """Deduplicate incoming events inside a 5-min host+category+session bucket.

        Returns:
            (IncidentRecord, deduplicated: bool) — True if correlated into an existing active incident.
        """
        obs_t = float(observation_ts if observation_ts is not None else time.time())
        dkey = compute_dedup_key(
            host_ip=host_ip,
            threat_category=threat_category,
            evidence_type=evidence_type,
            replay_session=replay_session,
            observation_ts=obs_t,
        )
        with self._lock:
            existing = self.db.find_active_by_dedup_key(dkey)
            if existing is not None:
                inc = self._incidents.get(existing["id"])
                if inc is None:
                    self._load_state()
                    inc = self._incidents.get(existing["id"])
                if inc is not None:
                    inc.updated_at = time.time()
                    inc.risk_score = max(float(inc.risk_score), float(risk_score))
                    self.db.add_evidence(
                        incident_id=inc.id,
                        evidence_type=evidence_type,
                        source=provenance,
                        value=evidence_payload or {"title": title, "risk_score": risk_score},
                        provenance=provenance,
                        polarity="SUPPORTING",
                        evidence_class=evidence_class,
                        observation_ts=obs_t,
                    )
                    self.db.upsert_incident(inc.to_dict(), dedup_key=dkey, source_session=replay_session)
                    self._record_audit_log(
                        incident_id=inc.id,
                        actor="DeduplicationEngine",
                        action="EVIDENCE_CORRELATED_DEDUP",
                        details={"dedup_key": dkey, "evidence_type": evidence_type, "target_ip": host_ip},
                    )
                    self._save_to_disk()
                    return inc, True

            new_id = f"INC-{uuid.uuid4().hex[:8].upper()}"
            inc = self.create_incident(
                incident_id=new_id,
                title=title,
                severity=severity,
                incident_type=incident_type,
                source_ip=source_ip,
                target_ip=host_ip,
                trace_id=f"TRACE-{new_id}",
                risk_score=risk_score,
                predicted_stage=threat_category,
                status=initial_status,
                source_replay_session=replay_session,
                dedup_key=dkey,
            )
            if evidence_payload:
                self.db.add_evidence(
                    incident_id=new_id,
                    evidence_type=evidence_type,
                    source=provenance,
                    value=evidence_payload,
                    provenance=provenance,
                    polarity="SUPPORTING",
                    evidence_class=evidence_class,
                    observation_ts=obs_t,
                )
            return inc, False

    def get_incident(self, incident_id: str) -> IncidentRecord | None:
        with self._lock:
            return self._incidents.get(incident_id)

    def list_incidents(self, limit: int = 100) -> list[IncidentRecord]:
        with self._lock:
            ordered = sorted(self._incidents.values(), key=lambda inc: inc.created_at, reverse=True)
            return ordered[:limit]

    def filter_incidents(
        self,
        *,
        search: str | None = None,
        status_filter: str | None = None,
        severity: str | None = None,
        target_ip: str | None = None,
        session_id: str | None = None,
        date_from: float | None = None,
        date_to: float | None = None,
        limit: int = 100,
    ) -> list[IncidentRecord]:
        """Filter incidents in-memory cleanly before sorting/truncating to limit."""
        norm_status = status_filter.strip().upper() if status_filter and status_filter.upper() != "ALL" else None
        norm_sev = severity.strip().upper() if severity and severity.upper() != "ALL" else None
        norm_tip = target_ip.strip() if target_ip else None
        norm_sess = session_id.strip() if session_id else None
        q = (search or "").strip().lower()

        with self._lock:
            matched: list[IncidentRecord] = []
            for inc in self._incidents.values():
                if norm_status and inc.status.value.upper() != norm_status:
                    continue
                if norm_sev and str(inc.severity).upper() != norm_sev:
                    continue
                if norm_tip and (inc.target_ip or "") != norm_tip:
                    continue
                ev_sum = inc.evidence_summary if isinstance(inc.evidence_summary, dict) else {}
                sess_val = str(inc.source_replay_session or ev_sum.get("replay_session_id", ""))
                if norm_sess and sess_val != norm_sess:
                    continue
                if date_from is not None and inc.created_at < date_from:
                    continue
                if date_to is not None and inc.created_at > date_to:
                    continue
                if q:
                    desc_txt = str(ev_sum.get("description") or "").lower()
                    if not (
                        q in (inc.id or "").lower()
                        or q in (inc.title or "").lower()
                        or q in (inc.target_ip or "").lower()
                        or q in (inc.source_ip or "").lower()
                        or q in (inc.predicted_stage or "").lower()
                        or q in (inc.severity or "").lower()
                        or q in inc.status.value.lower()
                        or q in desc_txt
                    ):
                        continue
                matched.append(inc)
            matched.sort(key=lambda inc: inc.created_at, reverse=True)
            return matched[:limit]

    def update_incident_status(
        self,
        incident_id: str,
        new_status: IncidentStatus,
        reason: str | None = None,
        actor: str = "System",
        final_outcome: str | None = None,
        enforce_fsm: bool = True,
    ) -> IncidentRecord:
        """Update incident lifecycle state with validated finite-state transitions."""
        with self._lock:
            inc = self._incidents.get(incident_id)
            if not inc:
                raise KeyError(f"Incident {incident_id} not found")
            old_status = inc.status
            if enforce_fsm:
                validate_incident_transition(old_status, new_status)
            inc.status = new_status
            inc.updated_at = time.time()
            if final_outcome is not None:
                inc.final_outcome = final_outcome
            self.db.upsert_incident(inc.to_dict(), dedup_key=inc.dedup_key, source_session=inc.source_replay_session)
            self._record_audit_log(
                incident_id=incident_id,
                actor=actor,
                action="STATUS_CHANGED",
                details={"old_status": old_status.value, "new_status": new_status.value, "reason": reason, "final_outcome": final_outcome},
            )
            self._save_to_disk()
            self._sync_supabase_incident(inc)
            return inc

    def attach_details(
        self,
        incident_id: str,
        anomalies: list[dict[str, Any]] | None = None,
        root_causes: list[dict[str, Any]] | None = None,
        remediation_plan: list[dict[str, Any]] | None = None,
        rollback_plan: list[dict[str, Any]] | None = None,
        execution_results: list[dict[str, Any]] | None = None,
        verification_report: dict[str, Any] | None = None,
        learning_record: dict[str, Any] | None = None,
        evidence_summary: dict[str, Any] | None = None,
        model_provenance: dict[str, Any] | None = None,
        final_outcome: str | None = None,
    ) -> IncidentRecord:
        with self._lock:
            inc = self._incidents.get(incident_id)
            if not inc:
                raise KeyError(f"Incident {incident_id} not found")
            if anomalies is not None:
                inc.anomalies = anomalies
            if root_causes is not None:
                inc.root_causes = root_causes
            if remediation_plan is not None:
                inc.remediation_plan = remediation_plan
            if rollback_plan is not None:
                inc.rollback_plan = rollback_plan
            if execution_results is not None:
                inc.execution_results = execution_results
            if verification_report is not None:
                inc.verification_report = verification_report
            if learning_record is not None:
                inc.learning_record = learning_record
            if evidence_summary is not None:
                inc.evidence_summary = evidence_summary
            if model_provenance is not None:
                inc.model_provenance = model_provenance
            if final_outcome is not None:
                inc.final_outcome = final_outcome
            inc.updated_at = time.time()
            self.db.upsert_incident(inc.to_dict(), dedup_key=inc.dedup_key, source_session=inc.source_replay_session)
            self._save_to_disk()
            return inc

    def add_log(self, incident_id: str, agent: str, message: str) -> None:
        with self._lock:
            inc = self._incidents.get(incident_id)
            ts = time.time()
            log_item = {
                "id": str(uuid.uuid4()),
                "incident_id": incident_id,
                "agent": agent,
                "message": message,
                "timestamp": ts,
            }
            if inc:
                inc.logs.append(log_item)
                inc.updated_at = ts
                self.db.upsert_incident(inc.to_dict(), dedup_key=inc.dedup_key, source_session=inc.source_replay_session)
            self._save_to_disk()

    def get_incident_dossier_bundle(self, incident_id: str) -> dict[str, Any] | None:
        """Return incident record joined with all normalized SQLite entities."""
        inc = self.get_incident(incident_id)
        if not inc:
            return None
        return {
            "incident": inc.to_dict(),
            "evidence": self.db.query_all(
                "SELECT * FROM incident_evidence WHERE incident_id = ? ORDER BY observation_ts DESC;",
                (incident_id,),
            ),
            "agent_executions": self.db.query_all(
                "SELECT * FROM agent_executions WHERE incident_id = ? ORDER BY step_order ASC, started_ts ASC;",
                (incident_id,),
            ),
            "proposals": self.db.query_all(
                "SELECT * FROM response_proposals WHERE incident_id = ? ORDER BY proposal_version DESC, created_ts DESC;",
                (incident_id,),
            ),
            "guardian_decisions": self.db.query_all(
                "SELECT * FROM guardian_decisions WHERE incident_id = ? ORDER BY evaluated_ts DESC;",
                (incident_id,),
            ),
            "approvals": self.db.query_all(
                "SELECT * FROM human_approvals WHERE incident_id = ? ORDER BY created_ts DESC;",
                (incident_id,),
            ),
            "simulations": self.db.query_all(
                "SELECT * FROM response_executions WHERE incident_id = ? ORDER BY started_ts DESC;",
                (incident_id,),
            ),
            "verifications": self.db.query_all(
                "SELECT * FROM verification_records WHERE incident_id = ? ORDER BY verified_ts DESC;",
                (incident_id,),
            ),
            "rlm_records": self.db.query_all(
                "SELECT * FROM reflective_learning_records WHERE incident_id = ? ORDER BY created_ts DESC;",
                (incident_id,),
            ),
            "audit_events": self.get_audit_trail(incident_id=incident_id),
        }

    # -----------------------------------------------------------------------
    # Human Approval Workflow
    # -----------------------------------------------------------------------

    def create_approval_request(
        self,
        incident_id: str,
        remediation_plan: list[dict[str, Any]],
        rollback_plan: list[dict[str, Any]],
        risk_score: float,
        predicted_stage: str,
        target_ip: str,
        guardian_assessment: dict[str, Any],
        reasons: list[str],
        blocking_reasons: list[str],
        ttl_seconds: float = 900.0,
        plan_version: int = 1,
        proposal_id: str | None = None,
    ) -> ApprovalRecord:
        """Create a pending approval request bound cryptographically to the exact proposal & plan hash."""
        if isinstance(guardian_assessment, dict) and guardian_assessment.get("approved") is False:
            raise ValueError("Cannot create human approval request for a Guardian-blocked proposal.")

        plan_hash = compute_plan_hash(remediation_plan)
        now = time.time()
        approval_id = f"APPR-{uuid.uuid4().hex[:8].upper()}"

        record = ApprovalRecord(
            id=approval_id,
            incident_id=incident_id,
            plan_hash=plan_hash,
            plan_version=plan_version,
            proposed_actions=remediation_plan,
            rollback_plan=rollback_plan,
            risk_score=float(risk_score),
            predicted_stage=predicted_stage,
            target_ip=target_ip,
            guardian_assessment=guardian_assessment,
            reasons=reasons,
            blocking_reasons=blocking_reasons,
            created_at=now,
            expires_at=now + ttl_seconds,
            status=ApprovalStatus.PENDING,
            proposal_id=proposal_id,
        )

        with self._lock:
            self._approvals[approval_id] = record
            inc = self._incidents.get(incident_id)
            if inc is None:
                # Auto-register parent incident context so SQLite foreign-key integrity always holds
                inc = self.create_incident(
                    incident_id=incident_id,
                    title=f"Approval Context: {predicted_stage} on {target_ip}",
                    severity="HIGH" if float(risk_score) >= 0.70 else "MEDIUM",
                    incident_type="PREDICTIVE",
                    target_ip=target_ip,
                    risk_score=float(risk_score),
                    predicted_stage=predicted_stage,
                    status=IncidentStatus.PENDING_APPROVAL,
                )
            inc.approval_id = approval_id
            inc.status = IncidentStatus.PENDING_APPROVAL
            inc.remediation_plan = remediation_plan
            inc.rollback_plan = rollback_plan
            inc.updated_at = now
            self.db.upsert_incident(inc.to_dict(), dedup_key=inc.dedup_key, source_session=inc.source_replay_session)

            self.db.upsert_approval(record.to_dict())
            self._record_audit_log(
                incident_id=incident_id,
                actor="GuardianAgent",
                action="APPROVAL_REQUESTED",
                details={
                    "approval_id": approval_id,
                    "proposal_id": proposal_id,
                    "plan_hash": plan_hash,
                    "plan_version": plan_version,
                    "expires_at": record.expires_at,
                    "actions_count": len(remediation_plan),
                    "target_ip": target_ip,
                },
                plan_hash=plan_hash,
            )
            self._save_to_disk()
            return record

    def invalidate_approvals_for_incident(self, incident_id: str, reason: str = "Proposal modified or superseded") -> int:
        """Invalidate any active PENDING approvals if the proposal changed."""
        count = 0
        with self._lock:
            for a in self._approvals.values():
                if a.incident_id == incident_id and a.status == ApprovalStatus.PENDING:
                    a.status = ApprovalStatus.INVALIDATED
                    a.decision_reason = reason
                    a.decided_at = time.time()
                    self.db.upsert_approval(a.to_dict())
                    self._record_audit_log(
                        incident_id=incident_id,
                        actor="ApprovalGate",
                        action="APPROVAL_INVALIDATED",
                        details={"approval_id": a.id, "reason": reason},
                        plan_hash=a.plan_hash,
                    )
                    count += 1
            if count > 0:
                self._save_to_disk()
        return count

    def get_approval(self, approval_id: str) -> ApprovalRecord | None:
        with self._lock:
            approval = self._approvals.get(approval_id)
            if approval and approval.is_expired:
                approval.status = ApprovalStatus.EXPIRED
                self.db.upsert_approval(approval.to_dict())
                inc = self._incidents.get(approval.incident_id)
                if inc and inc.status in (IncidentStatus.PENDING_APPROVAL, IncidentStatus.APPROVAL_PENDING):
                    inc.status = IncidentStatus.APPROVAL_EXPIRED
                    inc.updated_at = time.time()
                    self.db.upsert_incident(inc.to_dict(), dedup_key=inc.dedup_key, source_session=inc.source_replay_session)
                self._save_to_disk()
            return approval

    def list_pending_approvals(self) -> list[ApprovalRecord]:
        with self._lock:
            pending = []
            changed = False
            for a in self._approvals.values():
                if a.is_expired:
                    a.status = ApprovalStatus.EXPIRED
                    self.db.upsert_approval(a.to_dict())
                    changed = True
                elif a.status == ApprovalStatus.PENDING:
                    pending.append(a)
            if changed:
                self._save_to_disk()
            return sorted(pending, key=lambda a: a.created_at, reverse=True)

    def verify_approval_plan_integrity(self, approval_id: str) -> ApprovalRecord:
        """Verify live incident plan and DB proposal hash match approved plan_hash before execution."""
        with self._lock:
            record = self._approvals.get(approval_id)
            if not record:
                raise KeyError(f"Approval request {approval_id} not found")
            if record.is_expired:
                record.status = ApprovalStatus.EXPIRED
                self.db.upsert_approval(record.to_dict())
                raise ValueError(f"Approval request {approval_id} has expired and cannot execute.")

            # Reload latest DB approval row and verify hash wasn't altered outside transaction
            db_row = self.db.query_one("SELECT proposal_hash, authorization_status FROM human_approvals WHERE approval_id = ?;", (approval_id,))
            if db_row and db_row.get("proposal_hash") and db_row["proposal_hash"] != record.plan_hash:
                record.status = ApprovalStatus.INVALIDATED
                record.decision_reason = "Stored DB proposal_hash diverged from approved plan"
                self.db.upsert_approval(record.to_dict())
                self._record_audit_log(
                    incident_id=record.incident_id,
                    actor="GuardianIntegrityCheck",
                    action="POST_APPROVAL_TAMPER_DETECTED",
                    details={"approval_id": approval_id, "reason": "db_proposal_hash_mismatch"},
                    plan_hash=record.plan_hash,
                )
                raise ValueError(f"Post-approval tampering detected for {approval_id}: DB hash mismatch.")

            # Check live incident remediation_plan against approved plan_hash
            inc = self._incidents.get(record.incident_id)
            if inc and inc.remediation_plan:
                current_live_hash = compute_plan_hash(inc.remediation_plan)
                if current_live_hash != record.plan_hash:
                    record.status = ApprovalStatus.INVALIDATED
                    record.decision_reason = "Live incident remediation_plan modified after approval"
                    self.db.upsert_approval(record.to_dict())
                    self._record_audit_log(
                        incident_id=record.incident_id,
                        actor="GuardianIntegrityCheck",
                        action="POST_APPROVAL_TAMPER_DETECTED",
                        details={"approval_id": approval_id, "live_hash": current_live_hash, "approved_hash": record.plan_hash},
                        plan_hash=record.plan_hash,
                    )
                    raise ValueError(
                        f"Post-approval tampering detected: live incident plan hash '{current_live_hash}' != '{record.plan_hash}'."
                    )
            return record

    def approve(
        self,
        approval_id: str,
        operator_id: str,
        submitted_plan_hash: str | None = None,
        note: str | None = None,
    ) -> ApprovalRecord:
        """Authorize a pending remediation plan after checking expiry, status, Guardian veto, & hash binding."""
        with self._lock:
            record = self._approvals.get(approval_id)
            if not record:
                raise KeyError(f"Approval request {approval_id} not found")

            if record.is_expired:
                record.status = ApprovalStatus.EXPIRED
                self.db.upsert_approval(record.to_dict())
                inc = self._incidents.get(record.incident_id)
                if inc and inc.status in (IncidentStatus.PENDING_APPROVAL, IncidentStatus.APPROVAL_PENDING):
                    inc.status = IncidentStatus.APPROVAL_EXPIRED
                    self.db.upsert_incident(inc.to_dict(), dedup_key=inc.dedup_key, source_session=inc.source_replay_session)
                self._save_to_disk()
                raise ValueError(f"Approval request {approval_id} has expired and cannot be authorized.")

            if record.status != ApprovalStatus.PENDING:
                raise ValueError(f"Approval request {approval_id} is in state {record.status.value}, cannot approve.")

            if isinstance(record.guardian_assessment, dict) and (
                record.guardian_assessment.get("approved") is False
                or record.guardian_assessment.get("approved_for_pipeline") is False
            ):
                raise PermissionError(
                    f"Approval request {approval_id} blocked by Guardian policy veto; human approval cannot override Guardian."
                )

            # Verify live incident plan has not changed underneath the approval
            inc = self._incidents.get(record.incident_id)
            if inc and inc.remediation_plan:
                current_live_hash = compute_plan_hash(inc.remediation_plan)
                if current_live_hash != record.plan_hash:
                    record.status = ApprovalStatus.INVALIDATED
                    record.decision_reason = "Live remediation plan changed after approval request was created"
                    self.db.upsert_approval(record.to_dict())
                    self._save_to_disk()
                    raise ValueError(
                        f"Plan integrity mismatch: live incident plan hash '{current_live_hash}' != approval '{record.plan_hash}'."
                    )

            if submitted_plan_hash and submitted_plan_hash != record.plan_hash:
                raise ValueError(
                    f"Plan integrity check failed! Submitted plan hash '{submitted_plan_hash}' does not "
                    f"match recorded plan hash '{record.plan_hash}'. Remediation plan has changed and requires fresh approval."
                )

            decided_now = time.time()
            reason_txt = note or "Authorized for SAFE_MODE simulation by SOC operator"
            transitioned = self.db.transition_approval_status_atomic(
                approval_id,
                expected_status=ApprovalStatus.PENDING.value,
                new_status=ApprovalStatus.APPROVED.value,
                authorized_actor=operator_id,
                decision_reason=reason_txt,
                decided_ts=decided_now,
            )
            if not transitioned:
                raise ValueError(f"Concurrent state conflict: approval {approval_id} is no longer PENDING in SQLite.")

            record.status = ApprovalStatus.APPROVED
            record.decided_by = operator_id
            record.decided_at = decided_now
            record.decision_reason = reason_txt

            if inc:
                inc.status = IncidentStatus.REMEDIATING
                inc.updated_at = time.time()
                self.db.upsert_incident(inc.to_dict(), dedup_key=inc.dedup_key, source_session=inc.source_replay_session)

            self._record_audit_log(
                incident_id=record.incident_id,
                actor=operator_id,
                action="APPROVAL_GRANTED",
                details={"approval_id": approval_id, "note": note, "plan_hash": record.plan_hash, "scope": "LOCAL_SAFE_SIMULATION"},
                plan_hash=record.plan_hash,
            )
            self._save_to_disk(force=True)
            return record

    def reject(self, approval_id: str, operator_id: str, reason: str) -> ApprovalRecord:
        with self._lock:
            record = self._approvals.get(approval_id)
            if not record:
                raise KeyError(f"Approval request {approval_id} not found")

            if record.status != ApprovalStatus.PENDING:
                raise ValueError(f"Approval request {approval_id} is in state {record.status.value}, cannot reject.")

            decided_now = time.time()
            transitioned = self.db.transition_approval_status_atomic(
                approval_id,
                expected_status=ApprovalStatus.PENDING.value,
                new_status=ApprovalStatus.REJECTED.value,
                authorized_actor=operator_id,
                decision_reason=reason,
                decided_ts=decided_now,
            )
            if not transitioned:
                raise ValueError(f"Concurrent state conflict: approval {approval_id} is no longer PENDING in SQLite.")

            record.status = ApprovalStatus.REJECTED
            record.decided_by = operator_id
            record.decided_at = decided_now
            record.decision_reason = reason

            inc = self._incidents.get(record.incident_id)
            if inc:
                inc.status = IncidentStatus.REJECTED
                inc.final_outcome = f"Response rejected by reviewer ({operator_id}): {reason}"
                inc.updated_at = time.time()
                self.db.upsert_incident(inc.to_dict(), dedup_key=inc.dedup_key, source_session=inc.source_replay_session)

            self._record_audit_log(
                incident_id=record.incident_id,
                actor=operator_id,
                action="APPROVAL_REJECTED",
                details={"approval_id": approval_id, "reason": reason, "plan_hash": record.plan_hash},
                plan_hash=record.plan_hash,
            )
            self._save_to_disk()
            return record

    def cancel(self, approval_id: str, reason: str = "Plan superseded") -> ApprovalRecord:
        with self._lock:
            record = self._approvals.get(approval_id)
            if not record:
                raise KeyError(f"Approval request {approval_id} not found")

            if record.status == ApprovalStatus.PENDING:
                record.status = ApprovalStatus.CANCELLED
                record.decision_reason = reason
                record.decided_at = time.time()
                self.db.upsert_approval(record.to_dict())

                inc = self._incidents.get(record.incident_id)
                if inc and inc.status in (IncidentStatus.PENDING_APPROVAL, IncidentStatus.APPROVAL_PENDING):
                    inc.status = IncidentStatus.OPEN
                    inc.updated_at = time.time()
                    self.db.upsert_incident(inc.to_dict(), dedup_key=inc.dedup_key, source_session=inc.source_replay_session)

                self._record_audit_log(
                    incident_id=record.incident_id,
                    actor="System",
                    action="APPROVAL_CANCELLED",
                    details={"approval_id": approval_id, "reason": reason},
                )
                self._save_to_disk()
            return record

    def revoke(
        self,
        approval_id: str,
        operator_id: str = "SOC_Operator",
        reason: str = "Operator revoked authorization prior to execution",
    ) -> ApprovalRecord:
        """Explicitly revoke a PENDING or pre-execution APPROVED request so it cannot execute."""
        with self._lock:
            record = self._approvals.get(approval_id)
            if not record:
                raise KeyError(f"Approval request {approval_id} not found")
            if record.status in (ApprovalStatus.REJECTED, ApprovalStatus.EXPIRED, ApprovalStatus.REVOKED, ApprovalStatus.CANCELLED):
                raise ValueError(f"Approval request {approval_id} is already in terminal state {record.status.value}")
            inc = self._incidents.get(record.incident_id)
            if inc and inc.status in (IncidentStatus.RESOLVED, IncidentStatus.RESOLVED_SIMULATED):
                raise ValueError(f"Cannot revoke approval {approval_id}: incident {record.incident_id} already {inc.status.value}")

            decided_now = time.time()
            prev_status = record.status.value
            transitioned = self.db.transition_approval_status_atomic(
                approval_id,
                expected_status=prev_status,
                new_status=ApprovalStatus.REVOKED.value,
                authorized_actor=operator_id,
                decision_reason=reason,
                decided_ts=decided_now,
            )
            record.status = ApprovalStatus.REVOKED
            record.decided_by = operator_id
            record.decided_at = decided_now
            record.decision_reason = reason
            if not transitioned:
                self.db.upsert_approval(record.to_dict())
            try:
                from .execution_fence import execution_fence
                execution_fence.mark_incident_terminal(record.incident_id)
            except Exception:
                pass

            if inc and inc.status in (
                IncidentStatus.PENDING_APPROVAL,
                IncidentStatus.APPROVAL_PENDING,
                IncidentStatus.APPROVED,
                IncidentStatus.REMEDIATING,
            ):
                inc.status = IncidentStatus.ESCALATED
                inc.final_outcome = f"Authorization {approval_id} revoked by {operator_id}: {reason}"
                inc.updated_at = decided_now
                self.db.upsert_incident(inc.to_dict(), dedup_key=inc.dedup_key, source_session=inc.source_replay_session)

            self._record_audit_log(
                incident_id=record.incident_id,
                actor=operator_id,
                action="APPROVAL_REVOKED",
                details={"approval_id": approval_id, "reason": reason, "plan_hash": record.plan_hash},
                plan_hash=record.plan_hash,
            )
            self._save_to_disk(force=True)
            return record

    # -----------------------------------------------------------------------
    # Audit Trail
    # -----------------------------------------------------------------------

    def get_audit_trail(self, incident_id: str | None = None, limit: int = 500) -> list[dict[str, Any]]:
        """Return immutable hash-linked audit logs from SQLite."""
        if incident_id:
            rows = self.db.query_all(
                "SELECT * FROM audit_events WHERE incident_id = ? ORDER BY seq DESC LIMIT ?;",
                (incident_id, limit),
            )
        else:
            rows = self.db.query_all(
                "SELECT * FROM audit_events ORDER BY seq DESC LIMIT ?;",
                (limit,),
            )
        out: list[dict[str, Any]] = []
        for r in rows:
            try:
                details = json.loads(r["payload_json"])
            except Exception:
                details = {"raw": r["payload_json"]}
            out.append({
                "id": r["event_id"],
                "seq": r["seq"],
                "incident_id": r["incident_id"],
                "timestamp": float(r["event_ts"]),
                "timestamp_utc": r["event_at_utc"],
                "actor": r["actor_or_component"],
                "action": r["event_category"],
                "details": details,
                "plan_hash": details.get("plan_hash"),
                "prev_event_hash": r["prev_event_hash"],
                "event_hash": r["event_hash"],
            })
        return out

    def _record_audit_log(
        self,
        incident_id: str,
        actor: str,
        action: str,
        details: dict[str, Any],
        plan_hash: str | None = None,
    ) -> None:
        eid = str(uuid.uuid4())
        ts = time.time()
        payload = dict(details)
        if plan_hash is not None:
            payload["plan_hash"] = plan_hash
        res = self.db.append_audit_event(
            incident_id=incident_id,
            event_category=action,
            actor_or_component=actor,
            payload=payload,
            event_id=eid,
            event_ts=ts,
        )
        self._audit_logs.append(
            AuditLogEntry(
                id=eid,
                incident_id=incident_id,
                timestamp=ts,
                actor=actor,
                action=action,
                details=payload,
                plan_hash=plan_hash,
                event_hash=res.get("event_hash"),
                prev_event_hash=res.get("prev_event_hash"),
            )
        )

    # -----------------------------------------------------------------------
    # Persistence Sync (SQLite Authoritative + JSON Mirror)
    # -----------------------------------------------------------------------

    def _save_to_disk(self, force: bool = False) -> None:
        now = time.monotonic()
        if not force and (now - self._last_disk_save_ts) < 0.5:
            return
        try:
            data = {
                "incidents": {k: v.to_dict() for k, v in self._incidents.items()},
                "approvals": {k: v.to_dict() for k, v in self._approvals.items()},
                "audit_logs": [l.to_dict() for l in self._audit_logs[-500:]],
            }
            tmp_path = self.persistence_file.with_suffix(".json.tmp")
            tmp_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            os.replace(tmp_path, self.persistence_file)
            self._last_disk_save_ts = time.monotonic()
        except Exception as exc:
            logger.warning("Failed to persist JSON mirror %s: %s", self.persistence_file, exc)

    def _load_state(self) -> None:
        """Load incidents, approvals & audit logs cleanly from authoritative SQLite database."""
        with self._lock:
            self._incidents.clear()
            self._approvals.clear()
            self._audit_logs.clear()

            # Load JSON logs cache first if present to preserve incident.logs list
            json_logs_by_inc: dict[str, list[dict[str, Any]]] = {}
            if self.persistence_file.is_file():
                try:
                    jdata = json.loads(self.persistence_file.read_text(encoding="utf-8"))
                    for inc_id, d in (jdata.get("incidents") or {}).items():
                        json_logs_by_inc[inc_id] = d.get("logs", [])
                except Exception:
                    pass

            for r in self.db.query_all("SELECT * FROM incidents ORDER BY created_ts DESC;"):
                inc_id = r["id"]
                exec_rows = self.db.query_all(
                    "SELECT execution_id, agent_id, decision_reason, started_ts FROM agent_executions WHERE incident_id = ? ORDER BY step_order ASC, started_ts ASC;",
                    (inc_id,),
                )
                logs = json_logs_by_inc.get(inc_id) or [
                    {
                        "id": er["execution_id"],
                        "incident_id": inc_id,
                        "agent": er["agent_id"],
                        "message": er["decision_reason"] or "",
                        "timestamp": float(er["started_ts"]),
                    }
                    for er in exec_rows
                ]
                try:
                    st = IncidentStatus(r["status"])
                except ValueError:
                    st = IncidentStatus.OPEN

                self._incidents[inc_id] = IncidentRecord(
                    id=inc_id,
                    title=r["title"],
                    severity=r["severity"],
                    status=st,
                    incident_type=r["incident_type"],
                    created_at=float(r["created_ts"]),
                    updated_at=float(r["updated_ts"]),
                    source_ip=r.get("source_ip"),
                    target_ip=r.get("affected_host"),
                    trace_id=r.get("trace_id"),
                    risk_score=float(r["risk_score"]),
                    predicted_stage=r.get("predicted_stage") or "NORMAL",
                    anomalies=json.loads(r.get("anomalies_json") or "[]"),
                    root_causes=json.loads(r.get("root_causes_json") or "[]"),
                    remediation_plan=json.loads(r.get("remediation_plan_json") or "[]"),
                    rollback_plan=json.loads(r.get("rollback_plan_json") or "[]"),
                    execution_results=json.loads(r.get("execution_results_json") or "[]"),
                    verification_report=json.loads(r["verification_report_json"]) if r.get("verification_report_json") else None,
                    learning_record=json.loads(r["learning_record_json"]) if r.get("learning_record_json") else None,
                    approval_id=r.get("approval_id"),
                    logs=logs,
                    dedup_key=r.get("dedup_key"),
                    source_replay_session=r.get("source_replay_session"),
                    evidence_summary=json.loads(r.get("evidence_summary_json") or "{}"),
                    model_provenance=json.loads(r.get("model_provenance_json") or "{}"),
                    final_outcome=r.get("final_outcome"),
                )

            for a in self.db.query_all("SELECT * FROM human_approvals ORDER BY created_ts DESC;"):
                try:
                    ast = ApprovalStatus(a["authorization_status"])
                except ValueError:
                    ast = ApprovalStatus.PENDING
                self._approvals[a["approval_id"]] = ApprovalRecord(
                    id=a["approval_id"],
                    incident_id=a["incident_id"],
                    plan_hash=a["proposal_hash"],
                    plan_version=int(a.get("proposal_version") or 1),
                    proposed_actions=json.loads(a.get("action_summary_json") or "[]"),
                    rollback_plan=json.loads(a.get("rollback_plan_json") or "[]"),
                    risk_score=0.0,
                    predicted_stage=self._incidents[a["incident_id"]].predicted_stage if a["incident_id"] in self._incidents else "NORMAL",
                    target_ip=a.get("target_ip") or "",
                    guardian_assessment=json.loads(a.get("guardian_assessment_json") or "{}"),
                    reasons=json.loads(a.get("reasons_json") or "[]"),
                    blocking_reasons=json.loads(a.get("blocking_reasons_json") or "[]"),
                    created_at=float(a["created_ts"]),
                    expires_at=float(a["expires_ts"]),
                    status=ast,
                    decided_by=a.get("authorized_actor"),
                    decided_at=a.get("decided_ts"),
                    decision_reason=a.get("decision_reason"),
                    proposal_id=a.get("proposal_id"),
                )
                if a["incident_id"] in self._incidents:
                    self._approvals[a["approval_id"]].risk_score = self._incidents[a["incident_id"]].risk_score

            for r in self.db.query_all("SELECT * FROM audit_events ORDER BY seq ASC;"):
                try:
                    details = json.loads(r["payload_json"])
                except Exception:
                    details = {}
                self._audit_logs.append(
                    AuditLogEntry(
                        id=r["event_id"],
                        incident_id=r["incident_id"] or "",
                        timestamp=float(r["event_ts"]),
                        actor=r["actor_or_component"],
                        action=r["event_category"],
                        details=details,
                        plan_hash=details.get("plan_hash"),
                        event_hash=r["event_hash"],
                        prev_event_hash=r["prev_event_hash"],
                    )
                )

    def _sync_supabase_incident(self, record: IncidentRecord) -> None:
        try:
            from .agents import supabase
            if supabase:
                supabase.table("incidents").upsert({
                    "id": record.id,
                    "title": record.title,
                    "severity": record.severity,
                    "status": record.status.value,
                }).execute()
        except Exception:
            pass


# Module-level singleton
incident_approval_store = IncidentApprovalStore.get_instance()
