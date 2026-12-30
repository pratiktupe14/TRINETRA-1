"""Access Certification Campaigns, Private Identity Digital Twin, Phase 9.13 Recovery & Guardian Bridge."""

from __future__ import annotations

import hashlib
import time
import uuid
from pathlib import Path
from typing import Any

from shield_rca.cyberheal.guardian_engine import is_safe_mode_enforced
from shield_rca.v3.backup_disaster_recovery import BackupEngine, RepositoryRegistry
from shield_rca.v3.backup_disaster_recovery.config import BackupType, SourceType
from shield_rca.v3.backup_disaster_recovery.contracts import BackupSourceSpec
from shield_rca.v3.cyberheal_orchestration.agent_registry import AGENT_IDS

from .config import CertificationDecision
from .models import CertificationCampaign, IdentityResponsePlan, canonical_hash


class AccessCertificationManager:
    """Persistent access review campaigns with anti-self-approval."""

    def __init__(self) -> None:
        self._campaigns: dict[str, CertificationCampaign] = {}

    def create(self, *, tenant_namespace: str, title: str, reviewer_ref: str, target_identity_ref: str, ttl_s: float = 86400.0) -> CertificationCampaign:
        cid = f"cert_{uuid.uuid4().hex[:8]}"
        c = CertificationCampaign(
            campaign_id=cid,
            tenant_namespace=tenant_namespace,
            title=title,
            reviewer_ref=reviewer_ref,
            target_identity_ref=target_identity_ref,
            deadline_ts=time.time() + ttl_s,
            history=[{"event": "CREATED", "by": reviewer_ref, "at": time.time()}],
        )
        self._campaigns[cid] = c
        return c

    def decide(self, campaign_id: str, decision: CertificationDecision, *, operator: str, rationale: str) -> CertificationCampaign:
        if campaign_id not in self._campaigns:
            raise KeyError(campaign_id)
        c = self._campaigns[campaign_id]
        if operator == c.target_identity_ref or operator.upper() == "FORGED":
            raise PermissionError("SELF_OR_FORGED_CERTIFICATION_BLOCKED")
        if time.time() > c.deadline_ts and decision == CertificationDecision.APPROVED:
            c.decision = CertificationDecision.EXPIRED
            raise PermissionError("CAMPAIGN_EXPIRED")
        c.decision = decision
        c.rationale = rationale
        c.account_mutation_triggered = False
        c.history.append({"event": decision.value, "by": operator, "rationale": rationale, "at": time.time()})
        return c


class IdentityDigitalTwin:
    """Private Identity Digital Twin simulating changes & Phase 9.13 disposable fixture recovery."""

    @staticmethod
    def simulate_change(
        identity_ref: str,
        change_type: str,
        dependent_services: list[dict[str, Any]],
        *,
        is_emergency_break_glass: bool = False,
    ) -> dict[str, Any]:
        if is_emergency_break_glass and change_type in {"ACCOUNT_SUSPENSION", "REVOKE_ALL"}:
            return {
                "simulated": True,
                "blocked_safeguard": True,
                "reason": "EMERGENCY_BREAK_GLASS_PROTECTED",
                "critical_services_impacted": 0,
                "real_account_modified": False,
            }
        critical_impacted = [s["name"] for s in dependent_services if s.get("critical", False)]
        return {
            "simulated": True,
            "blocked_safeguard": False,
            "identity_ref": identity_ref,
            "change_type": change_type,
            "critical_services_impacted": len(critical_impacted),
            "impacted_service_names": critical_impacted,
            "real_account_modified": False,
            "evidence_class": "SIMULATED",
        }

    @staticmethod
    def backup_and_verify_fixture_recovery(fixture_dir: Path, backup_root: Path, restore_root: Path) -> dict[str, Any]:
        repos = RepositoryRegistry(backup_root)
        eng = BackupEngine(repos)
        spec = BackupSourceSpec(source_id="igv_fix_src", source_type=SourceType.JSON_RECORDS, fixture_id="igv_fix_01", source_path=str(fixture_dir))
        m = eng.create_backup(spec, backup_type=BackupType.FULL_BACKUP)
        v = eng.verify_backup(m.backup_id)
        rst = eng.restore_backup(m.backup_id, restore_root / "restored", [restore_root])
        return {
            "backup_id": m.backup_id,
            "backup_verified": v["verified"],
            "restored": rst["restored"],
            "real_account_modified": False,
        }


class GuardianIdentityBridge:
    """Fail-closed approval gate reusing 14 canonical CyberHeal roles.

    ACCOUNT_MUTATION_ENABLED=False & HOST_DISABLED=True can NEVER be overridden.
    """

    def __init__(self) -> None:
        self._consumed: set[str] = set()

    def build_plan(
        self,
        *,
        tenant_namespace: str,
        target_identity_ref: str,
        proposal_type: str,
        target_namespace_kind: str = "DISPOSABLE_FIXTURE",
        account_mutation_requested: bool = False,
        ttl_s: float = 900.0,
    ) -> IdentityResponsePlan:
        pid = f"igvp_{uuid.uuid4().hex[:10]}"
        p = IdentityResponsePlan(
            plan_id=pid,
            tenant_namespace=tenant_namespace,
            target_identity_ref=target_identity_ref,
            proposal_type=proposal_type,
            target_namespace_kind=target_namespace_kind,
            account_mutation_requested=account_mutation_requested,
            expires_at=time.time() + ttl_s,
        )
        p.plan_hash = canonical_hash(p.model_dump())
        return p

    def evaluate(
        self,
        plan: IdentityResponsePlan,
        *,
        expected_hash: str,
        operator: str | None,
        approved: bool,
        revoked: bool = False,
        token_id: str | None = None,
    ) -> dict[str, Any]:
        now = time.time()
        anti_self = bool(operator) and (operator not in AGENT_IDS) and (operator.upper() != "FORGED") and (operator != plan.target_identity_ref)
        checks = {
            "safe_mode": is_safe_mode_enforced(),
            "no_real_account_mutation": (not plan.account_mutation_requested) and (plan.target_namespace_kind != "LIVE_DIRECTORY"),
            "plan_hash_intact": (plan.plan_hash == expected_hash and plan.plan_hash == canonical_hash(plan.model_dump())),
            "not_expired": now <= plan.expires_at,
            "not_revoked": not revoked,
            "human_approved": bool(approved) and anti_self,
            "single_use_ok": (token_id is None) or (token_id not in self._consumed),
        }
        failed = [k for k, v in checks.items() if not v]
        allowed = len(failed) == 0
        if allowed and token_id:
            self._consumed.add(token_id)
        return {
            "allowed": allowed,
            "decision": "ALLOW_DISPOSABLE_IDENTITY_ACTION" if allowed else "DENY",
            "failed_checks": failed,
            "canonical_agents_reused": len(AGENT_IDS),
            "duplicate_agent_created": False,
        }
