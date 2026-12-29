"""Unified Incident Engine: lifecycle, severity, impact, merge & split (Phase 9.8)."""

from __future__ import annotations

import hashlib
from typing import Any

from shield_rca.v3.incident_intelligence.config import (
    ALLOWED_TRANSITIONS,
    GUARDIAN_REQUIRED,
    IncidentState,
    SEVERITY_SCORE,
    SEVERITY_WEIGHTS,
    SeverityLevel,
    TRANSITIONS_REQUIRING_RATIONALE,
)
from shield_rca.v3.incident_intelligence.evidence_contracts import EvidenceRecord, utc_now_iso


def assess_severity_and_priority(
    evidence_items: list[EvidenceRecord],
    correlations: list[dict[str, Any]],
    *,
    asset_criticality: float = 0.5,
    vuln_context_present: bool = False,
) -> dict[str, Any]:
    """Transparent, explainable heuristic severity & priority (NOT calibrated probability!)."""
    if not evidence_items:
        return {
            "severity": SeverityLevel.UNKNOWN.value,
            "priority": SeverityLevel.UNKNOWN.value,
            "impact": "UNKNOWN",
            "urgency": "LOW",
            "confidence": 0.0,
            "evidence_completeness": 0.0,
            "heuristic_score": 0.0,
            "is_calibrated_probability": False,
            "components": {},
        }

    # Anti-double-counting: deduplicate by root observation ID before counting strength
    roots: dict[str, EvidenceRecord] = {}
    for ev in evidence_items:
        rid = ev.derived_from_id or ev.evidence_id
        if rid not in roots or SEVERITY_SCORE.get(ev.severity, 0.25) > SEVERITY_SCORE.get(roots[rid].severity, 0.25):
            roots[rid] = ev
    uniq_ev = list(roots.values())

    ev_strength = max(SEVERITY_SCORE.get(e.severity, 0.25) for e in uniq_ev)
    indep_corr = sum(1 for c in correlations if c.get("independent_corroboration"))
    corr_score = min(1.0, indep_corr / 3.0)
    domains_cnt = len({e.source_domain for e in uniq_ev})
    disruption = min(1.0, 0.3 + 0.25 * sum(1 for e in uniq_ev if e.source_domain in {"APPLICATION", "SYSTEM_HEALTH"} and e.severity in {"HIGH", "CRITICAL"}))
    vuln_sc = 0.8 if vuln_context_present else 0.0
    freshness = 0.85 if all(e.timestamp_precision != "MISSING" for e in uniq_ev) else 0.45
    completeness = round(sum(1.0 for e in uniq_ev if e.evidence_quality == "COMPLETE") / max(1, len(uniq_ev)), 3)
    conf = round(sum(e.confidence for e in uniq_ev) / max(1, len(uniq_ev)), 3)

    comps = {
        "evidence_strength": round(ev_strength, 3),
        "asset_criticality": round(max(0.0, min(1.0, asset_criticality)), 3),
        "independent_corroboration": round(corr_score, 3),
        "service_disruption": round(disruption, 3),
        "vuln_context": round(vuln_sc, 3),
        "freshness": round(freshness, 3),
        "completeness": completeness,
    }
    score = round(sum(comps[k] * SEVERITY_WEIGHTS[k] for k in SEVERITY_WEIGHTS), 4)
    if score >= 0.80:
        sev = SeverityLevel.CRITICAL.value
    elif score >= 0.62:
        sev = SeverityLevel.HIGH.value
    elif score >= 0.42:
        sev = SeverityLevel.MEDIUM.value
    elif score >= 0.20:
        sev = SeverityLevel.LOW.value
    else:
        sev = SeverityLevel.INFORMATIONAL.value

    priority = sev if domains_cnt >= 2 or ev_strength >= 0.8 else ("LOW" if sev == "MEDIUM" else sev)
    impact = "SERVICE_DEGRADED" if disruption >= 0.55 else "INVESTIGATION_REQUIRED"
    urgency = "HIGH" if sev in {"CRITICAL", "HIGH"} else ("MEDIUM" if sev == "MEDIUM" else "LOW")

    return {
        "severity": sev,
        "priority": priority,
        "impact": impact,
        "urgency": urgency,
        "confidence": conf,
        "evidence_completeness": completeness,
        "unique_root_observations": len(uniq_ev),
        "heuristic_score": score,
        "is_calibrated_probability": False,
        "weights": SEVERITY_WEIGHTS,
        "components": comps,
    }


def validate_lifecycle_transition(
    current_state: str,
    target_state: str,
    *,
    operator_id: str | None,
    rationale: str | None,
    evidence_classes: list[str] | None = None,
) -> tuple[bool, str]:
    """Validate governed incident state transition strictly."""
    cur = current_state.upper().strip()
    tgt = target_state.upper().strip()
    if cur not in ALLOWED_TRANSITIONS:
        return False, f"Unknown current state: {cur}"
    if tgt not in {s.value for s in IncidentState}:
        return False, f"Unknown target state: {tgt}"
    if tgt not in ALLOWED_TRANSITIONS[cur]:
        return False, f"Disallowed transition: {cur} -> {tgt}"
    if tgt in TRANSITIONS_REQUIRING_RATIONALE:
        if not operator_id or not operator_id.strip():
            return False, f"Authenticated operator_id required for transition to {tgt}."
        if not rationale or len(rationale.strip()) < 6:
            return False, f"Rationale (>=6 chars) required for transition to {tgt}."
    # Prevent simulated or predicted-only evidence from auto-producing RESOLVED
    if tgt == "RESOLVED" and evidence_classes:
        if all(c in {"SIMULATED", "PREDICTED", "UNKNOWN"} for c in evidence_classes):
            return False, "Simulated or predicted-only evidence cannot verify incident resolution."
    return True, "ALLOWED"


def build_incident_envelope(
    title: str,
    category: str,
    evidence_items: list[EvidenceRecord],
    correlations: list[dict[str, Any]],
    *,
    namespace: str = "offline_lab",
    owner: str = "unassigned",
    description: str = "",
    asset_criticality: float = 0.5,
) -> dict[str, Any]:
    """Build a versioned Incident Envelope linked to its supporting evidence."""
    now = utc_now_iso()
    ev_ids = sorted({e.evidence_id for e in evidence_items})
    seed_hash = hashlib.sha256(f"{namespace}|{category}|{title}|{','.join(ev_ids)}".encode("utf-8")).hexdigest()[:12]
    inc_id = f"inci_{seed_hash}"
    dated = [e.observed_at_utc for e in evidence_items if e.observed_at_utc]
    domains = sorted({e.source_domain for e in evidence_items})
    assets = sorted({ent for e in evidence_items for ent in e.entity_refs})
    sev_info = assess_severity_and_priority(evidence_items, correlations, asset_criticality=asset_criticality)

    return {
        "incident_id": inc_id,
        "incident_version": 1,
        "source_namespace": namespace,
        "title": title[:180],
        "category": category[:80],
        "description": description[:600] or f"Correlated cross-domain investigation across {', '.join(domains)}.",
        "state": IncidentState.NEW.value,
        "source_domains": domains,
        "evidence_ids": ev_ids,
        "affected_assets": assets,
        "first_observed_utc": min(dated) if dated else None,
        "last_observed_utc": max(dated) if dated else None,
        "detected_at_utc": now,
        "severity": sev_info["severity"],
        "priority": sev_info["priority"],
        "confidence": sev_info["confidence"],
        "impact": sev_info["impact"],
        "urgency": sev_info["urgency"],
        "evidence_completeness": sev_info["evidence_completeness"],
        "severity_details": sev_info,
        "guardian_required": GUARDIAN_REQUIRED,
        "remediation_authorized": False,
        "owner": owner,
        "created_at": now,
        "updated_at": now,
    }


def merge_incidents(inc_a: dict[str, Any], inc_b: dict[str, Any], *, operator_id: str, rationale: str) -> dict[str, Any]:
    """Controlled merge preserving all source evidence & audit lineage."""
    if inc_a["source_namespace"] != inc_b["source_namespace"]:
        raise ValueError("Cannot merge incidents from incompatible namespaces.")
    merged_ev = sorted(set(inc_a["evidence_ids"]) | set(inc_b["evidence_ids"]))
    merged_dom = sorted(set(inc_a["source_domains"]) | set(inc_b["source_domains"]))
    merged_assets = sorted(set(inc_a["affected_assets"]) | set(inc_b["affected_assets"]))
    now = utc_now_iso()
    merged = dict(inc_a)
    merged.update({
        "incident_version": int(inc_a["incident_version"]) + 1,
        "evidence_ids": merged_ev,
        "source_domains": merged_dom,
        "affected_assets": merged_assets,
        "merged_from": sorted({inc_b["incident_id"]}),
        "updated_at": now,
        "last_operator": operator_id,
        "last_rationale": rationale,
    })
    return merged


def split_incident(inc: dict[str, Any], split_evidence_ids: list[str], *, new_title: str, operator_id: str, rationale: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Controlled split preserving original evidence in both resulting histories."""
    keep_set = set(inc["evidence_ids"]) - set(split_evidence_ids)
    move_set = set(inc["evidence_ids"]) & set(split_evidence_ids)
    if not keep_set or not move_set:
        raise ValueError("Split must leave non-empty evidence in both parent and child incidents.")
    now = utc_now_iso()
    parent = dict(inc)
    parent.update({
        "incident_version": int(inc["incident_version"]) + 1,
        "evidence_ids": sorted(keep_set),
        "updated_at": now,
        "last_operator": operator_id,
        "last_rationale": rationale,
    })
    child_id = "inci_" + hashlib.sha256(f"{inc['incident_id']}|split|{','.join(sorted(move_set))}".encode()).hexdigest()[:12]
    child = dict(inc)
    child.update({
        "incident_id": child_id,
        "incident_version": 1,
        "title": new_title[:180],
        "evidence_ids": sorted(move_set),
        "split_from": inc["incident_id"],
        "state": IncidentState.NEW.value,
        "created_at": now,
        "updated_at": now,
        "last_operator": operator_id,
        "last_rationale": rationale,
    })
    return parent, child
