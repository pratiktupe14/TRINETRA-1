"""Guardian System Repair Policy (Phase 7.5 — 24 Fail-Closed Checks)."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from ...cyberheal.guardian_engine import is_safe_mode_enforced
from .models import (
    PROTECTED_WINDOWS_SERVICES,
    RecoveryCategory,
    RecoveryProposal,
    compute_recovery_plan_hash,
)

HOST_DISABLED_CATEGORIES = frozenset({
    RecoveryCategory.OS_REPAIR_PROPOSAL,
    RecoveryCategory.UPDATE_RECOVERY_PROPOSAL,
})


@dataclass
class SystemGuardianDecision:
    decision_id: str
    action_id: str
    allowed: bool
    reason: str
    checks: dict[str, bool] = field(default_factory=dict)
    evaluated_ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class GuardianSystemRepairPolicy:
    """Fail-closed 24-check Guardian policy for OS/App recovery actions."""

    def __init__(self) -> None:
        self._authorized_endpoints: set[str] = {"LOCAL_HOST"}
        self._authorized_targets: set[str] = set()
        self._seen_idempotency: set[str] = set()
        self._emergency_stop = False

    def register_target(self, target_id: str) -> None:
        self._authorized_targets.add(target_id)

    def set_emergency_stop(self, active: bool) -> None:
        self._emergency_stop = bool(active)

    def evaluate(
        self,
        proposal: RecoveryProposal,
        *,
        expected_plan_hash: str,
        approval_expired: bool = False,
        approval_revoked: bool = False,
        evidence_fresh: bool = True,
        sufficient_evidence: bool = True,
        capability_supported: bool = True,
        privileges_ok: bool = True,
        resources_ok: bool = True,
        bounded_scope: bool = True,
        impact_acceptable: bool = True,
        dependency_safe: bool = True,
        rollback_feasible: bool = True,
        lab_isolated: bool = True,
        ownership_verified: bool = True,
    ) -> SystemGuardianDecision:
        tgt_l = proposal.target_identity.lower()
        is_protected_svc = tgt_l in PROTECTED_WINDOWS_SERVICES
        is_host_os_repair = (
            proposal.category in HOST_DISABLED_CATEGORIES
            and proposal.execution_environment not in ("SIMULATION", "ISOLATED_GUEST", "READ_ONLY")
        )
        no_arb_cmd = proposal.command_override is None
        bad_path = ".." in proposal.target_identity
        now = time.time()

        checks = {
            "1_authorized_endpoint": proposal.endpoint_id in self._authorized_endpoints,
            "2_authorized_target": proposal.target_identity in self._authorized_targets,
            "3_supported_capability": bool(capability_supported),
            "4_verified_target_identity": bool(ownership_verified) and not bad_path,
            "5_evidence_fresh": bool(evidence_fresh),
            "6_sufficient_evidence": bool(sufficient_evidence),
            "7_bounded_scope": bool(bounded_scope) and not bad_path,
            "8_required_privileges": bool(privileges_ok),
            "9_resource_availability": bool(resources_ok),
            "10_functional_impact_ok": bool(impact_acceptable),
            "11_dependency_impact_ok": bool(dependency_safe),
            "12_protected_service_ok": not is_protected_svc,
            "13_trusted_recovery_source": bool(proposal.trusted_source),
            "14_backup_verified": bool(proposal.backup_verified),
            "15_human_approval": bool(proposal.approval_ref),
            "16_approval_not_expired": (now <= proposal.expires_at) and not approval_expired,
            "17_approval_not_revoked": not approval_revoked,
            "18_plan_hash_intact": (
                proposal.plan_hash == compute_recovery_plan_hash(proposal)
                and proposal.plan_hash == expected_plan_hash
            ),
            "19_idempotent": proposal.idempotency_key not in self._seen_idempotency,
            "20_verification_defined": len(proposal.verification_criteria) > 0,
            "21_rollback_feasible": bool(rollback_feasible),
            "22_safe_execution_env": (not is_host_os_repair) and proposal.execution_environment != "HOST_DISABLED",
            "23_not_emergency_stopped": not self._emergency_stop,
            "24_lab_isolated_and_safe_mode": bool(lab_isolated) and is_safe_mode_enforced() and no_arb_cmd and not proposal.is_experimental_model_only,
        }
        failed = [k for k, v in checks.items() if not v]
        allowed = len(failed) == 0
        if allowed:
            self._seen_idempotency.add(proposal.idempotency_key)
            reason = f"Allowed in {proposal.execution_environment}."
        else:
            reason = f"Blocked by Guardian System Repair Policy: {', '.join(failed)}"
        return SystemGuardianDecision(
            decision_id=f"SGDEC-{uuid.uuid4().hex[:8].upper()}",
            action_id=proposal.action_id,
            allowed=allowed,
            reason=reason,
            checks=checks,
        )
