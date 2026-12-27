"""Unified Defensive Response Action Contract & Lifecycle FSM (Phase 7.0)."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ResponseActionType(str, Enum):
    MONITOR_TELEMETRY = "MONITOR_TELEMETRY"
    RATE_LIMIT_IP = "RATE_LIMIT_IP"
    BLOCK_IP = "BLOCK_IP"
    QUARANTINE_SERVICE = "QUARANTINE_SERVICE"
    RESTART_SERVICE = "RESTART_SERVICE"
    # Planned v2.0 typed extensions (simulation / fail-closed only in Phase 7.0)
    FIREWALL_RULE_BLOCK = "FIREWALL_RULE_BLOCK"
    MALWARE_QUARANTINE = "MALWARE_QUARANTINE"
    ENDPOINT_ISOLATE = "ENDPOINT_ISOLATE"
    CODE_PATCH_PROPOSE = "CODE_PATCH_PROPOSE"
    APP_SERVICE_RECOVER = "APP_SERVICE_RECOVER"
    OS_REPAIR_CHECK = "OS_REPAIR_CHECK"
    CONFIG_ROLLBACK = "CONFIG_ROLLBACK"
    BACKUP_RESTORE = "BACKUP_RESTORE"


HIGH_RISK_ACTIONS = frozenset({
    ResponseActionType.BLOCK_IP,
    ResponseActionType.QUARANTINE_SERVICE,
    ResponseActionType.RESTART_SERVICE,
    ResponseActionType.FIREWALL_RULE_BLOCK,
    ResponseActionType.MALWARE_QUARANTINE,
    ResponseActionType.ENDPOINT_ISOLATE,
    ResponseActionType.CODE_PATCH_PROPOSE,
    ResponseActionType.OS_REPAIR_CHECK,
    ResponseActionType.CONFIG_ROLLBACK,
    ResponseActionType.BACKUP_RESTORE,
})


class RiskClassification(str, Enum):
    MINIMAL = "MINIMAL"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ActionLifecycleState(str, Enum):
    PROPOSED = "PROPOSED"
    GUARDIAN_REVIEW = "GUARDIAN_REVIEW"
    APPROVED = "APPROVED"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    RESOLVED = "RESOLVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    APPROVAL_REVOKED = "APPROVAL_REVOKED"
    EXECUTION_FAILED = "EXECUTION_FAILED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    ROLLING_BACK = "ROLLING_BACK"
    ROLLED_BACK = "ROLLED_BACK"
    ESCALATED = "ESCALATED"
    EMERGENCY_STOPPED = "EMERGENCY_STOPPED"


VALID_ACTION_TRANSITIONS: dict[ActionLifecycleState, frozenset[ActionLifecycleState]] = {
    ActionLifecycleState.PROPOSED: frozenset({
        ActionLifecycleState.GUARDIAN_REVIEW,
        ActionLifecycleState.REJECTED,
        ActionLifecycleState.EXPIRED,
        ActionLifecycleState.EMERGENCY_STOPPED,
    }),
    ActionLifecycleState.GUARDIAN_REVIEW: frozenset({
        ActionLifecycleState.APPROVED,
        ActionLifecycleState.REJECTED,
        ActionLifecycleState.EXPIRED,
        ActionLifecycleState.ESCALATED,
        ActionLifecycleState.EMERGENCY_STOPPED,
    }),
    ActionLifecycleState.APPROVED: frozenset({
        ActionLifecycleState.EXECUTING,
        ActionLifecycleState.APPROVAL_REVOKED,
        ActionLifecycleState.EXPIRED,
        ActionLifecycleState.EMERGENCY_STOPPED,
    }),
    ActionLifecycleState.EXECUTING: frozenset({
        ActionLifecycleState.VERIFYING,
        ActionLifecycleState.EXECUTION_FAILED,
        ActionLifecycleState.EMERGENCY_STOPPED,
    }),
    ActionLifecycleState.VERIFYING: frozenset({
        ActionLifecycleState.RESOLVED,
        ActionLifecycleState.VERIFICATION_FAILED,
        ActionLifecycleState.ROLLING_BACK,
    }),
    ActionLifecycleState.EXECUTION_FAILED: frozenset({
        ActionLifecycleState.ROLLING_BACK,
        ActionLifecycleState.ESCALATED,
    }),
    ActionLifecycleState.VERIFICATION_FAILED: frozenset({
        ActionLifecycleState.ROLLING_BACK,
        ActionLifecycleState.ESCALATED,
    }),
    ActionLifecycleState.ROLLING_BACK: frozenset({
        ActionLifecycleState.ROLLED_BACK,
        ActionLifecycleState.ESCALATED,
    }),
    ActionLifecycleState.RESOLVED: frozenset(),
    ActionLifecycleState.REJECTED: frozenset(),
    ActionLifecycleState.EXPIRED: frozenset(),
    ActionLifecycleState.APPROVAL_REVOKED: frozenset(),
    ActionLifecycleState.ROLLED_BACK: frozenset(),
    ActionLifecycleState.ESCALATED: frozenset(),
    ActionLifecycleState.EMERGENCY_STOPPED: frozenset(),
}


def validate_transition(current: ActionLifecycleState, target: ActionLifecycleState) -> bool:
    """Return True iff transitioning `current -> target` obeys the explicit lifecycle FSM."""
    return target in VALID_ACTION_TRANSITIONS.get(current, frozenset())


class ResponseActionContract(BaseModel):
    """Typed, immutable-core defensive response proposal contract for TRINETRA v2.0."""

    model_config = ConfigDict(extra="forbid")

    action_id: str = Field(default_factory=lambda: f"ACT-{uuid.uuid4().hex[:10].upper()}")
    incident_id: str = Field(..., min_length=3, max_length=128)
    authorized_target: str = Field(..., min_length=1, max_length=256)
    action_type: ResponseActionType
    supporting_evidence_refs: list[str] = Field(default_factory=list)
    reason: str = Field(..., min_length=3, max_length=1024)
    expected_outcome: str = Field(..., min_length=3, max_length=512)
    risk_classification: RiskClassification = RiskClassification.MEDIUM
    required_permissions: list[str] = Field(default_factory=list)
    estimated_service_impact: Literal["NONE", "LOW", "MEDIUM", "HIGH", "CRITICAL"] = "LOW"
    preconditions: list[str] = Field(default_factory=list)
    approval_required: bool = True
    expires_at: float = Field(default_factory=lambda: time.time() + 900.0, gt=0.0)
    verification_criteria: dict[str, Any] = Field(default_factory=dict)
    rollback_plan: dict[str, Any] = Field(default_factory=dict)
    execution_environment: Literal["READ_ONLY", "SIMULATION", "ISOLATED_LAB", "HOST_RESTRICTED"] = "SIMULATION"
    idempotency_key: str = Field(default_factory=lambda: f"IDEMP-{uuid.uuid4().hex[:16].upper()}")
    lifecycle_state: ActionLifecycleState = ActionLifecycleState.PROPOSED
    plan_hash: str = Field(default="")

    @model_validator(mode="after")
    def _populate_plan_hash(self) -> "ResponseActionContract":
        if not self.plan_hash:
            self.plan_hash = compute_action_hash(self)
        return self

    def core_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "incident_id": self.incident_id,
            "authorized_target": self.authorized_target,
            "action_type": self.action_type.value,
            "reason": self.reason,
            "expected_outcome": self.expected_outcome,
            "risk_classification": self.risk_classification.value,
            "execution_environment": self.execution_environment,
            "rollback_plan": self.rollback_plan,
            "verification_criteria": self.verification_criteria,
            "idempotency_key": self.idempotency_key,
            "expires_at": round(float(self.expires_at), 3),
        }

    def transition_to(self, target: ActionLifecycleState) -> "ResponseActionContract":
        if not validate_transition(self.lifecycle_state, target):
            raise ValueError(f"Illegal action lifecycle transition: {self.lifecycle_state.value} -> {target.value}")
        return self.model_copy(update={"lifecycle_state": target})


def compute_action_hash(action: ResponseActionContract | dict[str, Any]) -> str:
    payload = action.core_dict() if isinstance(action, ResponseActionContract) else action
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
