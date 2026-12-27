"""Authoritative Guardian Safety & Blast-Radius Evaluation Engine for CyberHeal Phase 4.2.

Evaluates every ResponseProposal before human approval or isolated simulation execution.
Core Invariants:
- Guardian CANNOT be bypassed by Commander, Planner, Executor, Human Approval, or UI.
- SAFE_MODE=True is non-negotiable.
- Unknown target/safety or unknown asset criticality NEVER authorizes disruptive containment.
- Unknown dependency information explicitly flags blast radius as UNCERTAIN.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

from ..threat_intel.asset_store import AssetContextStore, AssetCriticality, asset_context_store

POLICY_VERSION = "4.2.0"

SUPPORTED_RESPONSE_ACTIONS = frozenset({
    "MONITOR_TELEMETRY",
    "RATE_LIMIT_IP",
    "BLOCK_IP",
    "QUARANTINE_SERVICE",
    "RESTART_SERVICE",
})

DISRUPTIVE_ACTIONS = frozenset({
    "BLOCK_IP",
    "QUARANTINE_SERVICE",
    "RESTART_SERVICE",
})


class GuardianDecisionType(str, Enum):
    ALLOW_SIMULATION = "ALLOW_SIMULATION"
    REQUIRE_HUMAN_APPROVAL = "REQUIRE_HUMAN_APPROVAL"
    BLOCKED = "BLOCKED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    UNKNOWN_SAFETY = "UNKNOWN_SAFETY"
    EXPIRED_PROPOSAL = "EXPIRED_PROPOSAL"
    INVALID_PROPOSAL = "INVALID_PROPOSAL"
    PROTECTED_ASSET = "PROTECTED_ASSET"
    INTEGRITY_FAILURE = "INTEGRITY_FAILURE"


def is_safe_mode_enforced() -> bool:
    """Return True strictly when SAFE_MODE=True and CYBERHEAL_SAFE_MODE!=false."""
    s1 = os.getenv("SAFE_MODE", "true").strip().lower() in ("true", "1", "yes")
    s2 = os.getenv("CYBERHEAL_SAFE_MODE", "true").strip().lower() in ("true", "1", "yes")
    return s1 and s2


def compute_proposal_hash(proposal_core: dict[str, Any]) -> str:
    canonical = json.dumps(proposal_core, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class BlastRadiusAssessment:
    target_asset: str
    proposed_action: str
    connected_hosts: list[str] = field(default_factory=list)
    known_dependencies: list[str] = field(default_factory=list)
    protected_assets_at_risk: list[str] = field(default_factory=list)
    estimated_severity: str = "LOW"
    dependency_uncertainty: bool = True
    benign_target_risk_note: str = "Benign false-positive containment prohibited without corroborating evidence"
    simulated_effect_scope: str = "ISOLATED_SIMULATION_ONLY"
    actual_real_world_disruption: float = 0.0  # Guaranteed 0 in SAFE_MODE=True; not a claim about live networks

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class GuardianDecisionRecord:
    decision_id: str
    proposal_id: str
    incident_id: str
    policy_version: str
    check_results: dict[str, dict[str, Any]]
    protected_asset_status: str
    safety_evaluation: str
    approval_required: bool
    approved_for_pipeline: bool
    final_decision: GuardianDecisionType
    blocking_reason: str | None
    explanation: str
    blast_radius: dict[str, Any]
    supporting_evidence: list[str]
    evaluated_ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["final_decision"] = self.final_decision.value
        return d


class GuardianSafetyEngine:
    """Comprehensive deterministic policy & blast-radius gatekeeper."""

    def __init__(self, asset_store: AssetContextStore | None = None) -> None:
        self.asset_store = asset_store or asset_context_store

    def estimate_blast_radius(
        self,
        target_asset: str,
        action_type: str,
        connected_hosts: list[str] | None = None,
        known_dependencies: list[str] | None = None,
    ) -> BlastRadiusAssessment:
        asset = self.asset_store.get_asset(target_asset)
        deps = list(known_dependencies or [])
        conns = list(connected_hosts or [])
        protected_risk: list[str] = []

        if asset and (asset.is_critical_infrastructure or asset.criticality == AssetCriticality.CRITICAL):
            protected_risk.append(f"{asset.ip} ({asset.hostname}, {asset.criticality.value})")
        for ch in conns:
            c_asset = self.asset_store.get_asset(ch)
            if c_asset and (c_asset.is_critical_infrastructure or c_asset.criticality == AssetCriticality.CRITICAL):
                protected_risk.append(f"{c_asset.ip} ({c_asset.hostname})")

        uncertainty = len(deps) == 0 and action_type in DISRUPTIVE_ACTIONS
        if action_type == "MONITOR_TELEMETRY":
            sev = "ZERO"
        elif action_type == "RATE_LIMIT_IP":
            sev = "LOW"
        elif action_type == "QUARANTINE_SERVICE" or protected_risk:
            sev = "HIGH"
        else:
            sev = "MEDIUM"

        return BlastRadiusAssessment(
            target_asset=target_asset,
            proposed_action=action_type,
            connected_hosts=conns,
            known_dependencies=deps,
            protected_assets_at_risk=protected_risk,
            estimated_severity=sev,
            dependency_uncertainty=uncertainty,
            simulated_effect_scope=f"LOCAL_SIMULATION:{action_type}->{target_asset}",
            actual_real_world_disruption=0.0,
        )

    def evaluate_proposal(
        self,
        *,
        proposal_id: str,
        incident_id: str,
        action_type: str,
        target_asset: str,
        proposal_hash: str,
        expected_hash: str | None = None,
        expires_ts: float | None = None,
        confidence_score: float = 0.0,
        evidence_count: int = 0,
        evidence_age_s: float = 0.0,
        conflicting_evidence: list[str] | None = None,
        asset_criticality: str | None = None,
        action_safety: str = "UNKNOWN",
        incident_status: str = "RESPONSE_PLANNED",
        duplicate_execution_exists: bool = False,
        simulation_available: bool = True,
        connected_hosts: list[str] | None = None,
        known_dependencies: list[str] | None = None,
        supporting_evidence_ids: list[str] | None = None,
        trigger_decision_type: str | None = None,
        is_experimental_model: bool = False,
        ood_detected: bool = False,
        abstention_status: bool = False,
        domain_compatibility: str | None = None,
        target_scope: str | None = None,
        raw_command_override: str | None = None,
        execution_mode: str = "SIMULATION",
        lab_env_id: str | None = None,
        authorized_target_id: str | None = None,
    ) -> GuardianDecisionRecord:
        now = time.time()
        norm_action = str(action_type or "").upper()
        norm_target = str(target_asset or "").strip()
        conflicts = list(conflicting_evidence or [])

        checks: dict[str, dict[str, Any]] = {}

        # 1. SAFE_MODE enforcement
        safe_ok = is_safe_mode_enforced()
        checks["safe_mode"] = {"passed": safe_ok, "detail": "SAFE_MODE=True enforced" if safe_ok else "SAFE_MODE disabled violation"}

        # 2. Supported action type
        act_ok = norm_action in SUPPORTED_RESPONSE_ACTIONS
        checks["supported_action"] = {"passed": act_ok, "detail": norm_action}

        # 3. Valid target identifier & Laboratory isolation gate
        invalid_targets = {"", "unknown", "0.0.0.0", "*", "none", "null"}
        tgt_ok = norm_target.lower() not in invalid_targets
        checks["valid_target"] = {"passed": tgt_ok, "detail": norm_target or "EMPTY"}

        norm_mode = str(execution_mode or "SIMULATION").upper().strip()
        is_lab_mode = norm_mode == "ISOLATED_LAB"
        lab_ok = True
        lab_detail = "Simulation-only mode (SAFE_MODE=True)"
        is_lab_target_allowlisted = False
        if is_lab_mode:
            from .lab_environment import lab_registry
            eff_lab_target = str(authorized_target_id or norm_target).strip()
            lab_obj = lab_registry.get(lab_env_id)
            if not lab_env_id or str(lab_env_id).upper() in ("PRODUCTION", "PROD", "HOST", "SYSTEM"):
                lab_ok = False
                lab_detail = f"Invalid laboratory environment '{lab_env_id}'"
            elif lab_obj is None or not lab_obj.get_status().get("running"):
                lab_ok = False
                lab_detail = f"Disposable lab '{lab_env_id}' is not active"
            elif eff_lab_target not in lab_obj.authorized_targets:
                lab_ok = False
                lab_detail = f"Target '{eff_lab_target}' outside lab allowlist {sorted(lab_obj.authorized_targets)}"
            else:
                is_lab_target_allowlisted = True
                lab_detail = f"Verified active lab '{lab_env_id}' & target '{eff_lab_target}'"
        checks["lab_isolation_gate"] = {
            "passed": lab_ok,
            "execution_mode": norm_mode,
            "lab_env_id": lab_env_id,
            "detail": lab_detail,
        }

        # 4. Asset identity, ownership/role, protection, maintenance
        asset = self.asset_store.get_asset(norm_target) if tgt_ok else None
        resolved_crit = asset.criticality.value if asset else str(asset_criticality or "UNKNOWN").upper()
        in_maint = bool(asset and asset.in_maintenance())
        is_protected = bool(
            (asset and (asset.is_critical_infrastructure or asset.criticality == AssetCriticality.CRITICAL))
            or resolved_crit == "CRITICAL"
        )
        if in_maint:
            conflicts.append(f"Target {norm_target} is currently inside an approved maintenance window")

        checks["asset_identity"] = {
            "passed": asset is not None or norm_action == "MONITOR_TELEMETRY" or is_lab_target_allowlisted,
            "known_asset": asset is not None or is_lab_target_allowlisted,
            "hostname": asset.hostname if asset else ("DISPOSABLE_LAB_TARGET" if is_lab_target_allowlisted else "UNREGISTERED"),
            "criticality": resolved_crit,
        }
        checks["protected_asset_check"] = {
            "passed": not (is_protected and norm_action in ("QUARANTINE_SERVICE", "RESTART_SERVICE")),
            "is_protected": is_protected,
            "in_maintenance": in_maint,
            "criticality": resolved_crit,
        }

        # 5. Evidence sufficiency, freshness, conflicts, confidence
        ev_sufficient = (evidence_count >= 1 and confidence_score >= 0.70) or (norm_action == "MONITOR_TELEMETRY" and confidence_score >= 0.30)
        ev_fresh = float(evidence_age_s) <= 3600.0
        no_conflicts = len(conflicts) == 0 or norm_action == "MONITOR_TELEMETRY"
        checks["evidence_sufficiency"] = {
            "passed": ev_sufficient,
            "evidence_count": evidence_count,
            "confidence_score": round(float(confidence_score), 4),
        }
        checks["evidence_freshness"] = {"passed": ev_fresh, "age_s": round(float(evidence_age_s), 2)}
        checks["conflicting_evidence"] = {"passed": no_conflicts, "conflicts": conflicts}

        # 6. Proposal integrity & expiry
        hash_ok = (expected_hash is None) or (proposal_hash == expected_hash)
        expiry_ok = (expires_ts is None) or (now <= float(expires_ts))
        checks["proposal_integrity"] = {"passed": hash_ok, "proposal_hash": proposal_hash}
        checks["proposal_expiry"] = {"passed": expiry_ok, "expires_ts": expires_ts}

        # 7. Blast radius
        blast = self.estimate_blast_radius(
            norm_target or "unknown",
            norm_action,
            connected_hosts=connected_hosts,
            known_dependencies=known_dependencies,
        )
        checks["blast_radius"] = {
            "passed": True,
            "estimated_severity": blast.estimated_severity,
            "dependency_uncertainty": blast.dependency_uncertainty,
        }

        # 8. Duplicate execution, incident state, simulation env
        checks["duplicate_execution"] = {"passed": not duplicate_execution_exists}
        valid_inc_state = incident_status not in ("REJECTED", "REJECTED_BY_HUMAN", "CLOSED_WITH_LIMITATIONS", "SUPPRESSED")
        checks["incident_status"] = {"passed": valid_inc_state, "status": incident_status}
        checks["simulation_environment"] = {"passed": simulation_available}

        # 9. Determine unknown safety condition
        unknown_safety = (
            (str(action_safety).upper() == "UNKNOWN" or resolved_crit == "UNKNOWN")
            and norm_action in DISRUPTIVE_ACTIONS
        )
        checks["known_safety_context"] = {
            "passed": not unknown_safety,
            "action_safety": action_safety,
            "asset_criticality": resolved_crit,
        }

        # 10. Experimental model / OOD / abstention gate (must NEVER authorize containment)
        norm_dcomp = str(domain_compatibility or "").upper()
        unsupported_dom = norm_dcomp in ("OOD_DOMAIN_SHIFT", "UNSUPPORTED_DOMAIN")
        exp_blocked = bool(
            (is_experimental_model or ood_detected or abstention_status or unsupported_dom)
            and norm_action != "MONITOR_TELEMETRY"
        )
        checks["experimental_model_gate"] = {
            "passed": not exp_blocked,
            "is_experimental_model": bool(is_experimental_model),
            "ood_detected": bool(ood_detected),
            "abstention_status": bool(abstention_status),
            "domain_compatibility": norm_dcomp or "N/A",
        }

        # 11. Broad action scope check (prohibit /0../23 CIDRs, all_hosts, wildcards)
        scope_str = f"{norm_target} {str(target_scope or '').strip()}".lower()
        broad_cidr = any(f"/{p}" in scope_str for p in range(0, 24))
        broad_kw = any(k in scope_str.split() for k in ("all", "subnet", "cluster", "global", "any", "all_hosts"))
        broad_scope_violation = (broad_cidr or broad_kw or "*" in scope_str) and norm_action != "MONITOR_TELEMETRY"
        checks["broad_action_scope"] = {
            "passed": not broad_scope_violation,
            "target_scope": str(target_scope or norm_target),
        }

        # 12. Arbitrary command injection prohibition
        cmd_tokens = (";", "&&", "||", "|", "`", "$(", "netsh", "iptables", "powershell", "cmd.exe", "/bin/sh", "bash ")
        cmd_haystack = f"{str(raw_command_override or '')} {norm_target}".lower()
        cmd_violation = bool(raw_command_override and str(raw_command_override).strip()) or any(t in cmd_haystack for t in cmd_tokens)
        checks["command_injection_guard"] = {
            "passed": not cmd_violation,
            "detail": "Arbitrary OS/shell commands strictly prohibited" if cmd_violation else "Typed allowlisted action only",
        }

        # Precedence-ordered authoritative decision
        blocking_reason: str | None = None
        if not safe_ok:
            final_dec = GuardianDecisionType.BLOCKED
            blocking_reason = "SAFE_MODE=True invariant violated"
        elif cmd_violation:
            final_dec = GuardianDecisionType.INVALID_PROPOSAL
            blocking_reason = "Arbitrary shell/OS command syntax rejected before simulation"
        elif broad_scope_violation:
            final_dec = GuardianDecisionType.INVALID_PROPOSAL
            blocking_reason = f"Excessively broad target scope '{target_scope or norm_target}' prohibited for {norm_action}"
        elif not hash_ok:
            final_dec = GuardianDecisionType.INTEGRITY_FAILURE
            blocking_reason = "Proposal cryptographic hash integrity mismatch"
        elif not expiry_ok:
            final_dec = GuardianDecisionType.EXPIRED_PROPOSAL
            blocking_reason = "Response proposal expired before evaluation"
        elif not lab_ok:
            final_dec = GuardianDecisionType.INVALID_PROPOSAL
            blocking_reason = lab_detail
        elif not act_ok or not tgt_ok or duplicate_execution_exists or not valid_inc_state or not simulation_available:
            final_dec = GuardianDecisionType.INVALID_PROPOSAL
            blocking_reason = (
                "Unsupported action" if not act_ok else
                "Invalid or unknown target asset identifier" if not tgt_ok else
                "Duplicate execution prohibited" if duplicate_execution_exists else
                f"Incident status '{incident_status}' ineligible" if not valid_inc_state else
                "Simulation environment unavailable"
            )
        elif exp_blocked:
            final_dec = GuardianDecisionType.INSUFFICIENT_EVIDENCE
            blocking_reason = (
                "Unpromoted experimental model / OOD / abstained prediction cannot authorize "
                f"containment action '{norm_action}'"
            )
        elif in_maint or not checks["protected_asset_check"]["passed"] or (is_protected and norm_action == "BLOCK_IP" and str(trigger_decision_type) != "HUMAN_REVIEW"):
            final_dec = GuardianDecisionType.PROTECTED_ASSET
            blocking_reason = conflicts[0] if in_maint else f"Protected critical asset ({resolved_crit}) prohibits unrestricted {norm_action}"
        elif not ev_fresh or not no_conflicts:
            final_dec = GuardianDecisionType.BLOCKED
            blocking_reason = "Stale evidence or conflicting operational signals"
        elif not ev_sufficient:
            final_dec = GuardianDecisionType.INSUFFICIENT_EVIDENCE
            blocking_reason = f"Insufficient evidence or RCA confidence ({confidence_score:.2f} < 0.70)"
        elif unknown_safety:
            final_dec = GuardianDecisionType.UNKNOWN_SAFETY
            blocking_reason = f"Unknown asset criticality ({resolved_crit}) or action safety ({action_safety}) prohibits disruptive action {norm_action}"
        else:
            requires_human = (
                norm_action in ("QUARANTINE_SERVICE", "RESTART_SERVICE")
                or resolved_crit in ("HIGH", "CRITICAL")
                or str(action_safety).upper() in ("RESTRICTED", "UNSAFE", "UNKNOWN")
                or trigger_decision_type == "HUMAN_REVIEW"
                or (norm_action == "BLOCK_IP" and trigger_decision_type is not None and trigger_decision_type != "AUTO_TRIGGER")
            )
            final_dec = GuardianDecisionType.REQUIRE_HUMAN_APPROVAL if requires_human else GuardianDecisionType.ALLOW_SIMULATION

        approved_for_pipeline = final_dec in (GuardianDecisionType.ALLOW_SIMULATION, GuardianDecisionType.REQUIRE_HUMAN_APPROVAL)
        approval_required = final_dec != GuardianDecisionType.ALLOW_SIMULATION

        return GuardianDecisionRecord(
            decision_id=f"GDEC-{uuid.uuid4().hex[:8].upper()}",
            proposal_id=proposal_id,
            incident_id=incident_id,
            policy_version=POLICY_VERSION,
            check_results=checks,
            protected_asset_status="PROTECTED_CRITICAL" if is_protected else ("MAINTENANCE" if in_maint else resolved_crit),
            safety_evaluation="SAFE_FOR_SIMULATION" if approved_for_pipeline else "DENIED",
            approval_required=approval_required,
            approved_for_pipeline=approved_for_pipeline,
            final_decision=final_dec,
            blocking_reason=blocking_reason,
            explanation=blocking_reason or f"All Guardian checks passed -> {final_dec.value} (SAFE_MODE simulation only)",
            blast_radius=blast.to_dict(),
            supporting_evidence=list(supporting_evidence_ids or []),
        )
