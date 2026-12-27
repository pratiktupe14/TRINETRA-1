"""Guardian Firewall Policy (Phase 7.3 — 24 Fail-Closed Checks)."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from ...cyberheal.guardian_engine import is_safe_mode_enforced
from .models import FirewallRecommendation, RuleOwnership

PROTECTED_MGMT_PORTS = frozenset({"22", "3389", "5985", "5986", "8000", "5173", "53"})


@dataclass
class FirewallGuardianDecision:
    decision_id: str
    allowed: bool
    reason: str
    checks: dict[str, bool] = field(default_factory=dict)
    evaluated_ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class GuardianFirewallPolicy:
    """Enforces 24 fail-closed safety checks before any firewall rule execution."""

    def __init__(self) -> None:
        self._authorized_endpoints: set[str] = set()
        self._seen_idempotency: set[str] = set()
        self._emergency_stop = False

    def register_endpoint(self, endpoint_id: str) -> None:
        if endpoint_id:
            self._authorized_endpoints.add(endpoint_id)

    def set_emergency_stop(self, active: bool) -> None:
        self._emergency_stop = bool(active)

    def evaluate(
        self,
        *,
        rec: FirewallRecommendation,
        idempotency_key: str,
        provider_supported: bool = True,
        approval_present: bool = False,
        approval_expired: bool = False,
        approval_revoked: bool = False,
        plan_hash_valid: bool = True,
        evidence_fresh: bool = True,
        has_privileges: bool = True,
        rule_ownership: RuleOwnership = RuleOwnership.TRINETRA_MANAGED,
        policy_conflict: bool = False,
        is_experimental_model_only: bool = False,
        ood_only: bool = False,
        raw_command: str | None = None,
        lab_isolated_verified: bool = True,
        rollback_feasible: bool = True,
        verification_defined: bool = True,
    ) -> FirewallGuardianDecision:
        now = time.time()
        scope_l = rec.target_scope.strip().lower()
        broad_scope = (
            not scope_l
            or "*" in scope_l
            or scope_l in ("any", "all", "0.0.0.0", "0.0.0.0/0", "::/0")
            or any(f"/{p}" in scope_l for p in range(0, 24))
        )
        blocks_mgmt = rec.port_scope.strip() in PROTECTED_MGMT_PORTS and rec.direction == "INBOUND"
        shell_bad = bool(raw_command and raw_command.strip()) or any(t in scope_l for t in (";", "&&", "||", "|", "`", "netsh", "powershell"))

        checks = {
            "safe_mode": is_safe_mode_enforced(),
            "not_emergency_stopped": not self._emergency_stop,
            "endpoint_registered": rec.endpoint_id in self._authorized_endpoints,
            "target_authorized": rec.execution_environment != "PHYSICAL_HOST",
            "provider_supported": bool(provider_supported),
            "evidence_provenance_present": len(rec.evidence_refs) > 0,
            "evidence_fresh": bool(evidence_fresh),
            "sufficient_threat_evidence": rec.evidence_confidence >= 0.70,
            "bounded_rule_scope": not broad_scope,
            "approved_response_type": rec.rule_type in ("TEMP_SCOPED_BLOCK", "INBOUND_RESTRICT", "OUTBOUND_RESTRICT", "REMOVE_TRINETRA_RULE", "EXPIRE_TRINETRA_RULE"),
            "privileges_satisfied": bool(has_privileges),
            "acceptable_connectivity_impact": rec.expected_impact != "CRITICAL",
            "protected_mgmt_ports_safe": not blocks_mgmt,
            "no_policy_conflict": not policy_conflict,
            "rule_ownership_safe": rule_ownership == RuleOwnership.TRINETRA_MANAGED,
            "approval_present": bool(approval_present),
            "approval_not_expired": not approval_expired,
            "approval_not_revoked": not approval_revoked,
            "plan_hash_valid": bool(plan_hash_valid),
            "not_duplicate_idempotency": idempotency_key not in self._seen_idempotency,
            "rule_expiration_valid": rec.expires_ts > now,
            "rollback_feasible": bool(rollback_feasible),
            "verification_defined": bool(verification_defined),
            "no_shell_or_model_only": not (shell_bad or is_experimental_model_only or ood_only) and bool(lab_isolated_verified),
        }
        failed = [k for k, v in checks.items() if not v]
        allowed = len(failed) == 0
        if allowed:
            self._seen_idempotency.add(idempotency_key)
            reason = f"Allowed strictly for {rec.execution_environment} (SAFE_MODE=True)."
        else:
            reason = f"Blocked by Guardian Firewall Policy: {', '.join(failed)}"
        return FirewallGuardianDecision(
            decision_id=f"FGDEC-{uuid.uuid4().hex[:8].upper()}",
            allowed=allowed,
            reason=reason,
            checks=checks,
        )
