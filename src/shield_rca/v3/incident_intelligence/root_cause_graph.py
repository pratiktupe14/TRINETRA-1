"""Evidence-based Root Cause Analysis, Timeline, Private Incident Graph & Digital Twin (Phase 9.8)."""

from __future__ import annotations

import hashlib
from typing import Any

from shield_rca.v3.incident_intelligence.config import HypothesisStatus
from shield_rca.v3.incident_intelligence.evidence_contracts import EvidenceRecord, utc_now_iso

_CATEGORY_RULES: list[tuple[str, str, set[str], str]] = [
    ("RESOURCE_EXHAUSTION", "Resource exhaustion (CPU/RAM/disk pressure)", {"ENDPOINT", "SYSTEM_HEALTH", "APPLICATION"}, "Inspect process/memory metrics and resource limits."),
    ("SERVICE_DEGRADATION", "Service degradation or elevated error rate", {"APPLICATION", "SYSTEM_HEALTH"}, "Verify owned service latency, error logs, and health checks."),
    ("AUTH_SERVICE_ISSUE", "Authentication or identity service anomaly", {"IDENTITY"}, "Review auth failure bursts and directory health."),
    ("NETWORK_INSTABILITY", "Network instability or unusual flow pattern", {"NETWORK", "DETECTION"}, "Inspect passive flow windows and packet-loss counters."),
    ("BACKUP_FAILURE", "Backup readiness or integrity degradation", {"BACKUP_RECOVERY"}, "Verify backup manifest hashes and retention schedules."),
    ("SECURITY_ALERT_REVIEW", "Security alert requiring analyst triage", {"DETECTION", "THREAT_INTEL", "VULNERABILITY", "AI_ANOMALY"}, "Review raw evidence and corroborate with independent telemetry."),
]


def generate_root_cause_hypotheses(
    incident_id: str,
    evidence_items: list[EvidenceRecord],
    *,
    verified_cause_override: str | None = None,
) -> list[dict[str, Any]]:
    """Rank evidence-backed root cause hypotheses without claiming statistical correlation = proof."""
    domains = {e.source_domain for e in evidence_items}
    out: list[dict[str, Any]] = []
    for code, desc, req_doms, verification in _CATEGORY_RULES:
        supp = [e.evidence_id for e in evidence_items if e.source_domain in req_doms]
        if not supp:
            continue
        contra = [
            e.evidence_id for e in evidence_items
            if e.raw_attributes.get("status") == "HEALTHY" and e.source_domain in req_doms
        ]
        missing = sorted(req_doms - domains)
        has_observed = any(e.evidence_class == "OBSERVED" for e in evidence_items if e.evidence_id in supp)
        # Never claim VERIFIED_CAUSE without explicit independent ground-truth override!
        if verified_cause_override and verified_cause_override == code:
            status = HypothesisStatus.VERIFIED_CAUSE.value
            conf = 0.92
        elif has_observed and len(supp) >= 2 and not contra:
            status = HypothesisStatus.PLAUSIBLE_CAUSE.value
            conf = round(min(0.82, 0.45 + 0.12 * len(supp)), 3)
        elif has_observed:
            status = HypothesisStatus.CORRELATED_EVENT.value
            conf = round(min(0.65, 0.35 + 0.08 * len(supp)), 3)
        else:
            status = HypothesisStatus.UNKNOWN_CAUSE.value
            conf = 0.25

        hid = "hyp_" + hashlib.sha256(f"{incident_id}|{code}".encode()).hexdigest()[:12]
        out.append({
            "hypothesis_id": hid,
            "incident_id": incident_id,
            "category": code,
            "description": desc,
            "status": status,
            "supporting_evidence": supp,
            "contradictory_evidence": contra,
            "missing_evidence": missing,
            "temporal_consistent": all(e.timestamp_precision != "MISSING" for e in evidence_items if e.evidence_id in supp),
            "alternative_explanations": ["Scheduled maintenance window", "Upstream dependency jitter", "Telemetry gap or benign burst"],
            "confidence": conf,
            "causality_claimed": status == HypothesisStatus.VERIFIED_CAUSE.value,
            "suggested_safe_verification": verification,
            "human_review_required": True,
        })

    if not out:
        out.append({
            "hypothesis_id": "hyp_" + hashlib.sha256(f"{incident_id}|UNKNOWN".encode()).hexdigest()[:12],
            "incident_id": incident_id,
            "category": "UNKNOWN_CAUSE",
            "description": "Insufficient corroborating evidence to rank a specific cause.",
            "status": HypothesisStatus.UNKNOWN_CAUSE.value,
            "supporting_evidence": [],
            "contradictory_evidence": [],
            "missing_evidence": ["OBSERVED_TELEMETRY"],
            "temporal_consistent": False,
            "alternative_explanations": ["Incomplete observation window"],
            "confidence": 0.1,
            "causality_claimed": False,
            "suggested_safe_verification": "Request additional read-only evidence from authorized sources.",
            "human_review_required": True,
        })
    return sorted(out, key=lambda h: h["confidence"], reverse=True)


def build_incident_timeline(evidence_items: list[EvidenceRecord], *, lifecycle_events: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Build unified event-time timeline keeping event_time strictly separate from ingested_at."""
    entries: list[dict[str, Any]] = []
    for e in evidence_items:
        entries.append({
            "entry_id": e.evidence_id,
            "entry_type": "EVIDENCE",
            "domain": e.source_domain,
            "event_time_num": e.observed_at_num,
            "event_time_utc": e.observed_at_utc,
            "ingested_at_utc": e.ingested_at_utc,
            "timestamp_precision": e.timestamp_precision,
            "evidence_class": e.evidence_class,
            "severity": e.severity,
            "summary": e.summary,
            "missing_evidence": bool(e.missing_fields),
        })
    for lc in lifecycle_events or []:
        entries.append({
            "entry_id": str(lc.get("id") or "lc"),
            "entry_type": "LIFECYCLE",
            "domain": "GOVERNANCE",
            "event_time_num": None,
            "event_time_utc": lc.get("created_at"),
            "ingested_at_utc": lc.get("created_at"),
            "timestamp_precision": "UTC_RECORDED",
            "evidence_class": "HUMAN_REVIEWED",
            "severity": "INFORMATIONAL",
            "summary": f"{lc.get('from_state')} -> {lc.get('to_state')} ({lc.get('operator_id')})",
            "missing_evidence": False,
        })
    return sorted(entries, key=lambda x: (x["event_time_num"] is None, x["event_time_num"] or 0.0, x["ingested_at_utc"] or ""))


def build_private_incident_graph(incident: dict[str, Any], evidence_items: list[EvidenceRecord], hypotheses: list[dict[str, Any]], *, max_nodes: int = 80) -> dict[str, Any]:
    """Private incident graph strictly separate from public MITRE Threat Intel KG; zero offensive paths."""
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    inc_id = incident["incident_id"]
    nodes[inc_id] = {"id": inc_id, "type": "INCIDENT", "label": incident["title"][:48], "severity": incident["severity"], "visibility": "PRIVATE"}

    for e in evidence_items:
        if len(nodes) >= max_nodes:
            break
        nodes[e.evidence_id] = {
            "id": e.evidence_id, "type": "EVIDENCE", "domain": e.source_domain,
            "label": f"{e.source_domain}:{e.evidence_class}", "severity": e.severity, "visibility": "PRIVATE",
        }
        edges.append({"from": inc_id, "to": e.evidence_id, "relation": "SUPPORTED_BY", "confidence": e.confidence, "provenance": e.provenance})
        for ent in e.entity_refs:
            if len(nodes) >= max_nodes:
                break
            if ent not in nodes:
                nodes[ent] = {"id": ent, "type": "PSEUDONYMOUS_ENTITY", "label": ent, "visibility": "PRIVATE"}
            edges.append({"from": e.evidence_id, "to": ent, "relation": "OBSERVES_ENTITY", "confidence": 0.9, "provenance": e.source_namespace})

    for h in hypotheses:
        if len(nodes) >= max_nodes:
            break
        hid = h["hypothesis_id"]
        nodes[hid] = {"id": hid, "type": "HYPOTHESIS", "label": h["category"], "status": h["status"], "visibility": "PRIVATE"}
        edges.append({"from": inc_id, "to": hid, "relation": "HAS_HYPOTHESIS", "confidence": h["confidence"], "provenance": "RCA_ENGINE"})

    return {
        "incident_id": inc_id,
        "visibility": "PRIVATE_ISOLATED",
        "offensive_paths_constructed": False,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "nodes": list(nodes.values()),
        "edges": edges,
    }


def build_incident_twin_state(incident: dict[str, Any], evidence_items: list[EvidenceRecord]) -> dict[str, Any]:
    """Versioned IncidentTwinState distinguishing OBSERVED/DERIVED/SIMULATED/PREDICTED/MISSING."""
    by_class: dict[str, int] = {"OBSERVED": 0, "DERIVED": 0, "SIMULATED": 0, "PREDICTED": 0, "INFERRED": 0, "HUMAN_REVIEWED": 0, "UNKNOWN": 0}
    by_dom: dict[str, list[str]] = {}
    for e in evidence_items:
        by_class[e.evidence_class] = by_class.get(e.evidence_class, 0) + 1
        by_dom.setdefault(e.source_domain, []).append(e.evidence_id)
    expected_domains = {"NETWORK", "ENDPOINT", "IDENTITY", "DETECTION", "APPLICATION", "SYSTEM_HEALTH", "BACKUP_RECOVERY"}
    missing_domains = sorted(expected_domains - set(by_dom.keys()))
    snap_id = "itwin_" + hashlib.sha256(f"{incident['incident_id']}|{incident['incident_version']}|{len(evidence_items)}".encode()).hexdigest()[:14]
    return {
        "twin_snapshot_id": snap_id,
        "schema_version": "incident-twin-v3.0",
        "incident_id": incident["incident_id"],
        "incident_version": incident["incident_version"],
        "lifecycle_state": incident["state"],
        "domain_refs": by_dom,
        "missing_domains": missing_domains,
        "evidence_class_breakdown": by_class,
        "evidence_completeness": incident["evidence_completeness"],
        "severity": incident["severity"],
        "confidence": incident["confidence"],
        "recovery_readiness": "READ_ONLY_VERIFICATION_ONLY",
        "captured_at_utc": utc_now_iso(),
    }
