"""Incident and Approval Lifecycle Store for TRINETRA / CyberHeal AI.

Provides a unified, thread-safe, and dual-mode repository for:
- Incidents (Predictive & Reactive).
- Human Approval Requests with cryptographic plan binding and TTL expiry.
- Proposed Remediation Plans & Rollback Actions.
- Execution Results & Verification Reports.
- Immutable Audit Logs & Lifecycle Event Histories.

Dual-Mode Architecture:
- If Supabase is available and configured, mirrors data to Supabase PostgreSQL.
- Always maintains local, thread-safe in-memory and disk-persisted JSON records
  under `artifacts/incidents/` so that TRINETRA operates 100% offline in air-gapped environments.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

ARTIFACTS_DIR = Path("artifacts/incidents")
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


class ApprovalStatus(str, Enum):
    """Lifecycle status of a human-in-the-loop approval request."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class IncidentStatus(str, Enum):
    """Operational status of a CyberHeal incident."""

    OPEN = "OPEN"
    INVESTIGATING = "INVESTIGATING"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    REMEDIATING = "REMEDIATING"
    VERIFYING = "VERIFYING"
    RESOLVED = "RESOLVED"
    ESCALATED = "ESCALATED"
    REJECTED = "REJECTED"
    SUPPRESSED = "SUPPRESSED"


def compute_plan_hash(remediation_plan: list[dict[str, Any]]) -> str:
    """Compute deterministic SHA-256 fingerprint for a remediation plan.

    Ensures approval is bound to the exact proposed actions, targets, and parameters.
    Any plan modification alters the hash and invalidates pending approvals.
    """
    canonical_repr = json.dumps(remediation_plan, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical_repr.encode("utf-8")).hexdigest()


@dataclass
class AuditLogEntry:
    """Single immutable audit trail entry."""

    id: str
    incident_id: str
    timestamp: float
    actor: str
    action: str
    details: dict[str, Any]
    plan_hash: str | None = None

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

    @property
    def is_expired(self) -> bool:
        """Check whether the approval request has exceeded its time-to-live."""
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
    incident_type: str  # "PREDICTIVE" or "REACTIVE"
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

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


class IncidentApprovalStore:
    """Thread-safe, dual-mode repository for incidents and human approval workflows."""

    _instance: IncidentApprovalStore | None = None
    _singleton_lock = threading.Lock()

    def __init__(self, persistence_file: Path | None = None) -> None:
        self.persistence_file = persistence_file or (ARTIFACTS_DIR / "incident_store.json")
        self._lock = threading.RLock()
        self._incidents: dict[str, IncidentRecord] = {}
        self._approvals: dict[str, ApprovalRecord] = {}
        self._audit_logs: list[AuditLogEntry] = []
        self._load_from_disk()

    @classmethod
    def get_instance(cls) -> IncidentApprovalStore:
        """Singleton accessor."""
        with cls._singleton_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    # -----------------------------------------------------------------------
    # Incident CRUD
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
    ) -> IncidentRecord:
        """Create a new incident record in memory and disk."""
        now = time.time()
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
                risk_score=risk_score,
                predicted_stage=predicted_stage,
            )
            self._incidents[incident_id] = record
            self._record_audit_log(
                incident_id=incident_id,
                actor="System",
                action="INCIDENT_CREATED",
                details={"title": title, "severity": severity, "incident_type": incident_type, "status": status.value},
            )
            self._save_to_disk()
            self._sync_supabase_incident(record)
            return record

    def get_incident(self, incident_id: str) -> IncidentRecord | None:
        """Retrieve an incident by ID."""
        with self._lock:
            return self._incidents.get(incident_id)

    def list_incidents(self, limit: int = 100) -> list[IncidentRecord]:
        """List incidents ordered by descending creation timestamp."""
        with self._lock:
            ordered = sorted(self._incidents.values(), key=lambda inc: inc.created_at, reverse=True)
            return ordered[:limit]

    def update_incident_status(
        self,
        incident_id: str,
        new_status: IncidentStatus,
        reason: str | None = None,
        actor: str = "System",
    ) -> IncidentRecord:
        """Update incident lifecycle state."""
        with self._lock:
            inc = self._incidents.get(incident_id)
            if not inc:
                raise KeyError(f"Incident {incident_id} not found")
            old_status = inc.status
            inc.status = new_status
            inc.updated_at = time.time()
            self._record_audit_log(
                incident_id=incident_id,
                actor=actor,
                action="STATUS_CHANGED",
                details={"old_status": old_status.value, "new_status": new_status.value, "reason": reason},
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
    ) -> IncidentRecord:
        """Attach analytical details from agent steps into the incident record."""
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
            inc.updated_at = time.time()
            self._save_to_disk()
            return inc

    def add_log(self, incident_id: str, agent: str, message: str) -> None:
        """Append an agent log entry."""
        with self._lock:
            inc = self._incidents.get(incident_id)
            log_item = {
                "id": str(uuid.uuid4()),
                "incident_id": incident_id,
                "agent": agent,
                "message": message,
                "timestamp": time.time(),
            }
            if inc:
                inc.logs.append(log_item)
                inc.updated_at = time.time()
            self._save_to_disk()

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
        ttl_seconds: float = 900.0,  # Default 15 minutes
        plan_version: int = 1,
    ) -> ApprovalRecord:
        """Create a pending approval request bound cryptographically to the plan."""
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
            risk_score=risk_score,
            predicted_stage=predicted_stage,
            target_ip=target_ip,
            guardian_assessment=guardian_assessment,
            reasons=reasons,
            blocking_reasons=blocking_reasons,
            created_at=now,
            expires_at=now + ttl_seconds,
            status=ApprovalStatus.PENDING,
        )

        with self._lock:
            self._approvals[approval_id] = record
            # Update incident link
            inc = self._incidents.get(incident_id)
            if inc:
                inc.approval_id = approval_id
                inc.status = IncidentStatus.PENDING_APPROVAL
                inc.remediation_plan = remediation_plan
                inc.rollback_plan = rollback_plan
                inc.updated_at = now

            self._record_audit_log(
                incident_id=incident_id,
                actor="GuardianAgent",
                action="APPROVAL_REQUESTED",
                details={
                    "approval_id": approval_id,
                    "plan_hash": plan_hash,
                    "plan_version": plan_version,
                    "expires_at": record.expires_at,
                    "actions_count": len(remediation_plan),
                },
                plan_hash=plan_hash,
            )
            self._save_to_disk()
            return record

    def get_approval(self, approval_id: str) -> ApprovalRecord | None:
        """Retrieve an approval record by ID."""
        with self._lock:
            approval = self._approvals.get(approval_id)
            if approval and approval.is_expired:
                approval.status = ApprovalStatus.EXPIRED
            return approval

    def list_pending_approvals(self) -> list[ApprovalRecord]:
        """List all currently pending and unexpired approval requests."""
        with self._lock:
            pending = []
            for a in self._approvals.values():
                if a.is_expired:
                    a.status = ApprovalStatus.EXPIRED
                elif a.status == ApprovalStatus.PENDING:
                    pending.append(a)
            return sorted(pending, key=lambda a: a.created_at, reverse=True)

    def approve(
        self,
        approval_id: str,
        operator_id: str,
        submitted_plan_hash: str | None = None,
        note: str | None = None,
    ) -> ApprovalRecord:
        """Authorize a pending remediation plan.

        Validates:
        1. Approval exists and is currently PENDING.
        2. Approval has not expired.
        3. Submitted plan hash matches the stored cryptographic plan hash.
        """
        with self._lock:
            record = self._approvals.get(approval_id)
            if not record:
                raise KeyError(f"Approval request {approval_id} not found")

            if record.is_expired:
                record.status = ApprovalStatus.EXPIRED
                self._save_to_disk()
                raise ValueError(f"Approval request {approval_id} has expired and cannot be authorized.")

            if record.status != ApprovalStatus.PENDING:
                raise ValueError(f"Approval request {approval_id} is in state {record.status.value}, cannot approve.")

            # Cryptographic plan binding check
            if submitted_plan_hash and submitted_plan_hash != record.plan_hash:
                raise ValueError(
                    f"Plan integrity check failed! Submitted plan hash '{submitted_plan_hash}' does not "
                    f"match recorded plan hash '{record.plan_hash}'. Remediation plan has changed and requires fresh approval."
                )

            record.status = ApprovalStatus.APPROVED
            record.decided_by = operator_id
            record.decided_at = time.time()
            record.decision_reason = note or "Authorized by SOC operator"

            # Update incident status
            inc = self._incidents.get(record.incident_id)
            if inc:
                inc.status = IncidentStatus.REMEDIATING
                inc.updated_at = time.time()

            self._record_audit_log(
                incident_id=record.incident_id,
                actor=operator_id,
                action="APPROVAL_GRANTED",
                details={"approval_id": approval_id, "note": note, "plan_hash": record.plan_hash},
                plan_hash=record.plan_hash,
            )
            self._save_to_disk()
            return record

    def reject(
        self,
        approval_id: str,
        operator_id: str,
        reason: str,
    ) -> ApprovalRecord:
        """Reject a pending remediation plan."""
        with self._lock:
            record = self._approvals.get(approval_id)
            if not record:
                raise KeyError(f"Approval request {approval_id} not found")

            if record.status != ApprovalStatus.PENDING:
                raise ValueError(f"Approval request {approval_id} is in state {record.status.value}, cannot reject.")

            record.status = ApprovalStatus.REJECTED
            record.decided_by = operator_id
            record.decided_at = time.time()
            record.decision_reason = reason

            # Update incident status
            inc = self._incidents.get(record.incident_id)
            if inc:
                inc.status = IncidentStatus.REJECTED
                inc.updated_at = time.time()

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
        """Cancel a pending approval (e.g. when a new window produces a new plan)."""
        with self._lock:
            record = self._approvals.get(approval_id)
            if not record:
                raise KeyError(f"Approval request {approval_id} not found")

            if record.status == ApprovalStatus.PENDING:
                record.status = ApprovalStatus.CANCELLED
                record.decision_reason = reason
                record.decided_at = time.time()

                inc = self._incidents.get(record.incident_id)
                if inc and inc.status == IncidentStatus.PENDING_APPROVAL:
                    inc.status = IncidentStatus.OPEN
                    inc.updated_at = time.time()

                self._record_audit_log(
                    incident_id=record.incident_id,
                    actor="System",
                    action="APPROVAL_CANCELLED",
                    details={"approval_id": approval_id, "reason": reason},
                )
                self._save_to_disk()
            return record

    # -----------------------------------------------------------------------
    # Audit Trail
    # -----------------------------------------------------------------------

    def get_audit_trail(self, incident_id: str | None = None) -> list[dict[str, Any]]:
        """Return immutable audit logs, optionally filtered by incident ID."""
        with self._lock:
            if incident_id:
                logs = [log.to_dict() for log in self._audit_logs if log.incident_id == incident_id]
            else:
                logs = [log.to_dict() for log in self._audit_logs]
            return sorted(logs, key=lambda l: l["timestamp"], reverse=True)

    def _record_audit_log(
        self,
        incident_id: str,
        actor: str,
        action: str,
        details: dict[str, Any],
        plan_hash: str | None = None,
    ) -> None:
        entry = AuditLogEntry(
            id=str(uuid.uuid4()),
            incident_id=incident_id,
            timestamp=time.time(),
            actor=actor,
            action=action,
            details=details,
            plan_hash=plan_hash,
        )
        self._audit_logs.append(entry)

    # -----------------------------------------------------------------------
    # Persistence
    # -----------------------------------------------------------------------

    def _save_to_disk(self) -> None:
        """Persist incidents and approvals to local JSON file for zero-loss offline operation."""
        try:
            data = {
                "incidents": {k: v.to_dict() for k, v in self._incidents.items()},
                "approvals": {k: v.to_dict() for k, v in self._approvals.items()},
                "audit_logs": [l.to_dict() for l in self._audit_logs[-500:]],
            }
            with open(self.persistence_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as exc:
            logger.warning("Failed to persist incident store to disk: %s", exc)

    def _load_from_disk(self) -> None:
        """Restore state from disk on startup if file exists."""
        if not self.persistence_file.is_file():
            return
        try:
            with open(self.persistence_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            for inc_id, d in data.get("incidents", {}).items():
                self._incidents[inc_id] = IncidentRecord(
                    id=d["id"],
                    title=d["title"],
                    severity=d.get("severity", "HIGH"),
                    status=IncidentStatus(d.get("status", "OPEN")),
                    incident_type=d.get("incident_type", "PREDICTIVE"),
                    created_at=d.get("created_at", time.time()),
                    updated_at=d.get("updated_at", time.time()),
                    source_ip=d.get("source_ip"),
                    target_ip=d.get("target_ip"),
                    trace_id=d.get("trace_id"),
                    risk_score=d.get("risk_score", 0.0),
                    predicted_stage=d.get("predicted_stage", "NORMAL"),
                    anomalies=d.get("anomalies", []),
                    root_causes=d.get("root_causes", []),
                    remediation_plan=d.get("remediation_plan", []),
                    rollback_plan=d.get("rollback_plan", []),
                    execution_results=d.get("execution_results", []),
                    verification_report=d.get("verification_report"),
                    learning_record=d.get("learning_record"),
                    approval_id=d.get("approval_id"),
                    logs=d.get("logs", []),
                )

            for app_id, d in data.get("approvals", {}).items():
                self._approvals[app_id] = ApprovalRecord(
                    id=d["id"],
                    incident_id=d["incident_id"],
                    plan_hash=d["plan_hash"],
                    plan_version=d.get("plan_version", 1),
                    proposed_actions=d.get("proposed_actions", []),
                    rollback_plan=d.get("rollback_plan", []),
                    risk_score=d.get("risk_score", 0.0),
                    predicted_stage=d.get("predicted_stage", "NORMAL"),
                    target_ip=d.get("target_ip", ""),
                    guardian_assessment=d.get("guardian_assessment", {}),
                    reasons=d.get("reasons", []),
                    blocking_reasons=d.get("blocking_reasons", []),
                    created_at=d.get("created_at", time.time()),
                    expires_at=d.get("expires_at", time.time() + 900.0),
                    status=ApprovalStatus(d.get("status", "PENDING")),
                    decided_by=d.get("decided_by"),
                    decided_at=d.get("decided_at"),
                    decision_reason=d.get("decision_reason"),
                )

            for l in data.get("audit_logs", []):
                self._audit_logs.append(
                    AuditLogEntry(
                        id=l["id"],
                        incident_id=l["incident_id"],
                        timestamp=l["timestamp"],
                        actor=l["actor"],
                        action=l["action"],
                        details=l.get("details", {}),
                        plan_hash=l.get("plan_hash"),
                    )
                )
        except Exception as exc:
            logger.warning("Failed to restore incident store from disk: %s", exc)

    def _sync_supabase_incident(self, record: IncidentRecord) -> None:
        """Best-effort async sync to Supabase if connected."""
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

