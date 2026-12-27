"""Guardian Endpoint Isolation Policy (Phase 7.6 — 25 Fail-Closed Checks)."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from ...cyberheal.guardian_engine import is_safe_mode_enforced
from .models import (
    ContainmentProposal,
    DeviceEnrollmentClass,
    ManagedEndpoint,
    compute_containment_plan_hash,
)

ELIGIBLE_ENROLLMENT_CLASSES = frozenset({
    DeviceEnrollmentClass.REGISTERED_MANAGED_DEVICE,
    DeviceEnrollmentClass.ISOLATED_LAB_DEVICE,
})


@dataclass
class IsolationGuardianDecision:
    decision_id: str
    proposal_id: str
    allowed: bool
    reason: str
    checks: dict[str, bool] = field(default_factory=dict)
    evaluated_ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class GuardianEndpointIsolationPolicy:
    """Enforces 25 fail-closed checks at the containment execution boundary."""

    def __init__(self) -> None:
        self._seen_idempotency: set[str] = set()
        self._emergency_stop = False

    def set_emergency_stop(self, active: bool) -> None:
        self._emergency_stop = bool(active)

    def evaluate(
        self,
        proposal: ContainmentProposal,
        endpoint: ManagedEndpoint | None,
        *,
        expected_plan_hash: str,
        provider_supported: bool = True,
        evidence_provenance_ok: bool = True,
        evidence_fresh: bool = True,
        sufficient_evidence: bool = True,
        proportionate_scope: bool = True,
        permissions_ok: bool = True,
        impact_assessed: bool = True,
        approval_expired: bool = False,
        approval_revoked: bool = False,
        lab_isolated: bool = True,
        resources_ok: bool = True,
    ) -> IsolationGuardianDecision:
        now = time.time()
        enrolled = endpoint is not None and endpoint.enrollment_class in ELIGIBLE_ENROLLMENT_CLASSES
        verified_id = endpoint is not None and bool(endpoint.verified_ts) and endpoint.managed_endpoint_id == proposal.verified_target_identity
        owner_ok = endpoint is not None and endpoint.owner_authorized
        not_host = endpoint is not None and not endpoint.is_trinetra_host and proposal.execution_environment != "PHYSICAL_HOST"
        not_entire_net = proposal.containment_scope.upper() not in ("*", "ALL", "ENTIRE_NETWORK", "SUBNET_ALL")

        checks = {
            "1_explicit_enrollment": enrolled,
            "2_verified_identity": verified_id,
            "3_owner_authorization": owner_ok,
            "4_supported_provider": bool(provider_supported),
            "5_evidence_provenance": bool(evidence_provenance_ok),
            "6_evidence_fresh": bool(evidence_fresh),
            "7_sufficient_evidence": bool(sufficient_evidence),
            "8_proportionate_scope": bool(proportionate_scope) and not_entire_net,
            "9_required_permissions": bool(permissions_ok),
            "10_device_role_safe": not_host,
            "11_impact_assessed": bool(impact_assessed),
            "12_management_channel_preserved": bool(proposal.management_connectivity_preserved),
            "13_recovery_access_available": bool(proposal.recovery_access_available),
            "14_human_approval": bool(proposal.approval_ref),
            "15_approval_not_expired": (now <= proposal.expires_at) and not approval_expired,
            "16_approval_not_revoked": not approval_revoked,
            "17_plan_hash_intact": (
                proposal.plan_hash == compute_containment_plan_hash(proposal)
                and proposal.plan_hash == expected_plan_hash
            ),
            "18_idempotent": proposal.idempotency_key not in self._seen_idempotency,
            "19_max_duration_bounded": 1 <= proposal.max_duration_sec <= 86400,
            "20_verification_defined": len(proposal.verification_conditions) > 0,
            "21_reintegration_defined": len(proposal.reintegration_plan) > 0,
            "22_safe_execution_env": proposal.execution_environment != "PHYSICAL_HOST",
            "23_lab_isolated": bool(lab_isolated),
            "24_not_emergency_stopped": not self._emergency_stop,
            "25_safe_mode_and_no_untrusted_override": (
                is_safe_mode_enforced()
                and resources_ok
                and proposal.command_override is None
                and not proposal.is_experimental_model_only
                and not proposal.ood_only
            ),
        }
        failed = [k for k, v in checks.items() if not v]
        allowed = len(failed) == 0
        if allowed:
            self._seen_idempotency.add(proposal.idempotency_key)
            reason = f"Allowed in {proposal.execution_environment}."
        else:
            reason = f"Blocked by Guardian Endpoint Isolation Policy: {', '.join(failed)}"
        return IsolationGuardianDecision(
            decision_id=f"IGDEC-{uuid.uuid4().hex[:8].upper()}",
            proposal_id=proposal.proposal_id,
            allowed=allowed,
            reason=reason,
            checks=checks,
        )
