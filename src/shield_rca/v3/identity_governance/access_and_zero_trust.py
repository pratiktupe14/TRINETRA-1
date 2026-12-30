"""RBAC/ABAC Entitlement Resolver, Session Posture, Zero Trust Simulator & Explainable Identity Risk."""

from __future__ import annotations

import time
from typing import Any

from .config import MfaComplianceState, ZeroTrustOutcome
from .models import IdentityRecord


def resolve_effective_access(
    identity_ref: str,
    direct_grants: list[dict[str, Any]],
    group_memberships: dict[str, list[str]],
    group_grants: dict[str, list[dict[str, Any]]],
    *,
    now_ts: float | None = None,
    sod_pairs: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Bounded deterministic effective-access resolver with cycle, expiry, deny & SoD checks."""
    now = now_ts if now_ts is not None else time.time()
    visited_groups: set[str] = set()
    circular_detected = False
    stack = list(group_memberships.get(identity_ref, []))
    path_seen: set[str] = set()

    # Bounded DFS preventing runaway circular group graphs
    steps = 0
    while stack and steps < 256:
        steps += 1
        g = stack.pop()
        if g in path_seen:
            circular_detected = True
            continue
        if g in visited_groups:
            continue
        visited_groups.add(g)
        path_seen.add(g)
        for parent in group_memberships.get(g, []):
            if parent in path_seen:
                circular_detected = True
            elif parent not in visited_groups:
                stack.append(parent)

    all_grants = list(direct_grants)
    for g in sorted(visited_groups):
        all_grants.extend(group_grants.get(g, []))

    allows: set[str] = set()
    denies: set[str] = set()
    expired: list[str] = []
    conflicts: list[str] = []

    for gr in all_grants:
        perm = str(gr.get("permission", "")).strip()
        if not perm:
            continue
        exp = gr.get("expires_at")
        if exp is not None and float(exp) < now:
            expired.append(perm)
            continue
        eff = str(gr.get("effect", "ALLOW")).upper()
        if eff == "DENY":
            denies.add(perm)
        elif eff == "ALLOW":
            allows.add(perm)

    # Explicit DENY takes strict precedence over ALLOW
    for p in sorted(allows & denies):
        conflicts.append(p)
    effective = sorted(allows - denies)

    sod_violations = []
    for p1, p2 in (sod_pairs or []):
        if p1 in effective and p2 in effective:
            sod_violations.append([p1, p2])

    return {
        "identity_ref": identity_ref,
        "resolved_groups": sorted(visited_groups),
        "effective_permissions": effective,
        "explicitly_denied": sorted(denies),
        "expired_grants": sorted(set(expired)),
        "policy_conflicts": conflicts,
        "circular_group_detected": circular_detected,
        "sod_violations": sod_violations,
        "analytical_only_not_trinetra_authz": True,
    }


def evaluate_session_posture(source_record: dict[str, Any]) -> dict[str, Any]:
    """Never reconstruct or invent sessions when source lacks session evidence."""
    if not source_record.get("session_ref") or not source_record.get("auth_timestamp"):
        return {"status": "SESSION_RECONSTRUCTION_UNSUPPORTED", "tokens_collected": False, "reason": "Source lacks required session evidence."}
    return {
        "status": "SESSION_METADATA_ONLY",
        "session_ref": source_record["session_ref"],
        "auth_timestamp": source_record["auth_timestamp"],
        "tokens_collected": False,
        "real_session_revoked": False,
    }


def simulate_zero_trust_decision(req: dict[str, Any]) -> dict[str, Any]:
    """Deterministic Zero Trust policy simulator — fails closed on unknown critical evidence."""
    reasons: list[str] = []
    required_fields = ("identity_assurance", "mfa_state", "device_posture", "resource_sensitivity", "authorized")
    missing = [f for f in required_fields if req.get(f) is None]
    if missing:
        return {"outcome": ZeroTrustOutcome.INSUFFICIENT_EVIDENCE.value, "reasons": [f"Missing critical evidence: {missing}"], "enforced_live": False}

    if req.get("evidence_stale"):
        return {"outcome": ZeroTrustOutcome.REQUIRE_ADDITIONAL_VERIFICATION.value, "reasons": ["Evidence stale; fresh verification required."], "enforced_live": False}
    if req.get("policy_conflict"):
        return {"outcome": ZeroTrustOutcome.POLICY_CONFLICT.value, "reasons": ["Conflicting explicit policy directives."], "enforced_live": False}
    if req.get("is_emergency_break_glass"):
        return {"outcome": ZeroTrustOutcome.REQUIRE_HUMAN_REVIEW.value, "reasons": ["Emergency break-glass access requires human review."], "enforced_live": False}
    if not req.get("authorized"):
        return {"outcome": ZeroTrustOutcome.DENY_SIMULATED.value, "reasons": ["Identity not authorized for target resource."], "enforced_live": False}

    sens = str(req["resource_sensitivity"]).upper()
    mfa = str(req["mfa_state"]).upper()
    posture = str(req["device_posture"]).upper()
    if sens in {"HIGH", "CRITICAL"} and mfa != MfaComplianceState.ENFORCED.value:
        reasons.append(f"MFA state {mfa} is not ENFORCED for {sens} resource.")
        return {"outcome": ZeroTrustOutcome.REQUIRE_ADDITIONAL_VERIFICATION.value, "reasons": reasons, "enforced_live": False}
    if posture != "COMPLIANT":
        reasons.append(f"Device posture is {posture}.")
        return {"outcome": ZeroTrustOutcome.DENY_SIMULATED.value, "reasons": reasons, "enforced_live": False}
    return {"outcome": ZeroTrustOutcome.ALLOW_SIMULATED.value, "reasons": ["All simulated Zero Trust checks satisfied."], "enforced_live": False}


def compute_explainable_identity_risk(record: IdentityRecord, *, failed_auth_ratio: float | None = None) -> dict[str, Any]:
    """Deduplicated heuristic identity risk (NOT a calibrated probability or confirmed compromise)."""
    score = 0.0
    factors = []
    missing = []
    if not record.mfa_enforced:
        score += 25.0
        factors.append({"factor": "mfa_not_enforced", "contribution": 25.0})
    if record.is_privileged:
        score += 20.0
        factors.append({"factor": "privileged_identity", "contribution": 20.0})
    if record.last_activity_days_ago is None:
        missing.append("last_activity_days_ago")
    elif record.last_activity_days_ago >= 90:
        score += 15.0
        factors.append({"factor": "dormant_90d", "contribution": 15.0})
    if record.owner_ref == "UNASSIGNED":
        score += 10.0
        factors.append({"factor": "missing_owner", "contribution": 10.0})
    if failed_auth_ratio is None:
        missing.append("failed_auth_ratio")
    else:
        add_s = round(min(30.0, max(0.0, failed_auth_ratio) * 30.0), 2)
        score += add_s
        factors.append({"factor": "auth_failure_ratio", "contribution": add_s})
    score = round(min(100.0, score), 2)
    cat = "HIGH" if score >= 65 else ("ELEVATED" if score >= 40 else ("MODERATE" if score >= 20 else "LOW"))
    return {
        "identity_ref": record.identity_ref,
        "risk_category": cat,
        "heuristic_score": score,
        "is_calibrated_probability": False,
        "confirmed_compromise": False,
        "contributing_factors": factors,
        "missing_fields": missing,
        "limitations": "Heuristic score only; NOT a calibrated probability or confirmed compromise.",
    }
