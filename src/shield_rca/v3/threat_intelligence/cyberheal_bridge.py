"""Guardian-isolated ThreatIntelAgent context bridge & read-only World Model context (Phase 9.2).

Zero duplicate agents; zero modification of v2 cyberheal.db or 280-D/65-D model dimensions.
"""

from __future__ import annotations

import hashlib
import time
from typing import Any


def build_threat_intel_bridge_packet(
    *,
    subject_id: str,
    knowledge_refs: list[str],
    confidence_category: str,
    freshness_state: str,
    defensive_mappings: list[str] | None = None,
    contradictory_evidence: list[str] | None = None,
    missing_information: list[str] | None = None,
) -> dict[str, Any]:
    key = hashlib.sha256(f"{subject_id}|{','.join(sorted(knowledge_refs))}|{confidence_category}".encode()).hexdigest()[:20]
    return {
        "packet_id": f"tib_{key}",
        "dedup_key": key,
        "subject_id": subject_id,
        "target_agent_context": "ThreatIntelAgent",
        "knowledge_refs": sorted(set(knowledge_refs)),
        "defensive_mappings": sorted(set(defensive_mappings or [])),
        "confidence_category": confidence_category,
        "freshness_state": freshness_state,
        "contradictory_evidence": contradictory_evidence or [],
        "missing_information": missing_information or [],
        "human_review_recommended": True,
        "remediation_authorized": False,
        "host_execution_enabled": False,
        "automatic_blocking_enabled": False,
        "automatic_quarantine_enabled": False,
        "automatic_patching_enabled": False,
        "guardian_required": True,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def build_world_model_context_metadata(
    *,
    snapshot_id: str | None,
    classification: str,
    freshness_state: str,
    completeness_ratio: float,
    missing_evidence_fields: list[str] | None = None,
) -> dict[str, Any]:
    """Advisory-only contextual metadata for future World Model integration.

    Strictly preserves frozen v1/v2 280-D (Domain A) and 31-D/65-D (Domain B) model inputs.
    """
    return {
        "schema_version": "wm-context-v1.0-advisory",
        "knowledge_snapshot_id": snapshot_id,
        "observed_classification": classification,
        "freshness_state": freshness_state,
        "evidence_completeness": round(max(0.0, min(completeness_ratio, 1.0)), 4),
        "missing_evidence_mask": missing_evidence_fields or [],
        "domain_a_280d_altered": False,
        "domain_b_ctu13_altered": False,
        "causal_intervention_claim": False,
        "advisory_only": True,
    }
