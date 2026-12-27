"""Guardian v2.0 Policy Foundation & Emergency-Stop Governance (Phase 7.0).

Extends existing Guardian v4.2.0 invariants without replacing or weakening them.
Simulation remains the active execution mode; host-mutating modes fail closed.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

from ..cyberheal.guardian_engine import is_safe_mode_enforced
from .action_contract import HIGH_RISK_ACTIONS, ResponseActionContract, ResponseActionType, compute_action_hash

GUARDIAN_V2_POLICY_VERSION = "2.0.0-foundation"


class ExecutionMode(str, Enum):
    READ_ONLY_OBSERVATION = "READ_ONLY_OBSERVATION"
    SIMULATION_ONLY = "SIMULATION_ONLY"
    APPROVED_LAB = "APPROVED_LAB"
    HUMAN_APPROVED_HOST = "HUMAN_APPROVED_HOST"
    PREAUTHORIZED_LOW_RISK = "PREAUTHORIZED_LOW_RISK"


@dataclass
class GuardianV2Decision:
    decision_id: str
    action_id: str
    policy_version: str
    execution_mode: str
    allowed: bool
    reason: str
    checks: dict[str, bool] = field(default_factory=dict)
    evaluated_ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class GuardianV2PolicyEngine:
    """Versioned v2.0 policy foundation with emergency-stop and idempotency fencing."""

    def __init__(self, active_mode: ExecutionMode = ExecutionMode.SIMULATION_ONLY) -> None:
        self._lock = threading.RLock()
        self.active_mode = active_mode
        self._emergency_stop = False
        self._emergency_reason: str | None = None
        self._execution_disabled = False
        self._seen_idempotency_keys: set[str] = set()
        self._authorized_targets: set[str] = set()
        self._audit_log: list[dict[str, Any]] = []

    def get_audit_log(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(item) for item in self._audit_log]

    def register_authorized_target(self, target_id: str) -> None:
        with self._lock:
            t = str(target_id or "").strip()
            if t:
                self._authorized_targets.add(t)

    def trigger_emergency_stop(self, reason: str = "Operator emergency stop") -> None:
        with self._lock:
            self._emergency_stop = True
            self._emergency_reason = reason

    def clear_emergency_stop(self) -> None:
        with self._lock:
            self._emergency_stop = False
            self._emergency_reason = None

    def set_execution_disabled(self, disabled: bool) -> None:
        with self._lock:
            self._execution_disabled = bool(disabled)

    def is_emergency_stopped(self) -> bool:
        with self._lock:
            return self._emergency_stop

    def is_execution_disabled(self) -> bool:
        with self._lock:
            return self._execution_disabled or self._emergency_stop

    def evaluate(
        self,
        action: ResponseActionContract,
        *,
        requested_mode: ExecutionMode | None = None,
        approval_present: bool = False,
        approval_expired: bool = False,
        approval_revoked: bool = False,
        expected_plan_hash: str | None = None,
        is_experimental_model: bool = False,
        ood_detected: bool = False,
        evidence_uncertain: bool = False,
        require_registered_target: bool = True,
    ) -> GuardianV2Decision:
        mode = requested_mode or self.active_mode
        now = time.time()
        checks: dict[str, bool] = {}

        with self._lock:
            safe_ok = is_safe_mode_enforced()
            checks["safe_mode"] = safe_ok
            checks["not_emergency_stopped"] = not self._emergency_stop
            checks["execution_enabled"] = not self._execution_disabled
            checks["host_mode_blocked_in_phase7_0"] = mode != ExecutionMode.HUMAN_APPROVED_HOST
            checks["action_supported"] = isinstance(action.action_type, ResponseActionType)
            checks["target_valid"] = bool(action.authorized_target.strip()) and action.authorized_target.strip().lower() not in {"*", "0.0.0.0", "unknown"}
            checks["target_authorized"] = (not require_registered_target) or (action.authorized_target in self._authorized_targets)
            checks["plan_hash_intact"] = (
                action.plan_hash == compute_action_hash(action)
                and (expected_plan_hash is None or action.plan_hash == expected_plan_hash)
            )
            checks["not_expired"] = (now <= action.expires_at) and (not approval_expired)
            checks["not_revoked"] = not approval_revoked
            checks["not_duplicate_idempotency"] = action.idempotency_key not in self._seen_idempotency_keys
            is_high_risk = action.action_type in HIGH_RISK_ACTIONS
            checks["experimental_model_blocked"] = not (is_experimental_model and is_high_risk)
            checks["ood_evidence_blocked"] = not (ood_detected and is_high_risk)
            checks["evidence_certain"] = not (evidence_uncertain and is_high_risk)
            needs_approval = is_high_risk or action.approval_required
            checks["approval_satisfied"] = (not needs_approval) or approval_present

            failed = [k for k, v in checks.items() if not v]
            allowed = len(failed) == 0
            if allowed:
                self._seen_idempotency_keys.add(action.idempotency_key)
                reason = f"Allowed under policy {GUARDIAN_V2_POLICY_VERSION} ({mode.value})."
            elif self._emergency_stop:
                reason = f"EMERGENCY_STOP active: {self._emergency_reason}"
            else:
                reason = f"Blocked by Guardian v2.0 checks: {', '.join(failed)}"

            dec = GuardianV2Decision(
                decision_id=f"G2DEC-{uuid.uuid4().hex[:8].upper()}",
                action_id=action.action_id,
                policy_version=GUARDIAN_V2_POLICY_VERSION,
                execution_mode=mode.value,
                allowed=allowed,
                reason=reason,
                checks=checks,
            )
            self._audit_log.append(dec.to_dict())
            return dec
