"""Transparent, deterministic intelligence confidence assessment (Phase 9.2).

NEVER counts repeated copies of the same source as independent corroboration.
NEVER labels heuristic categories as calibrated probabilities.
"""

from __future__ import annotations

from typing import Any

from shield_rca.v3.threat_intelligence.models import ConfidenceCategory


def assess_evidence_confidence(evidence_items: list[dict[str, Any]]) -> dict[str, Any]:
    if not evidence_items:
        return {
            "category": ConfidenceCategory.UNKNOWN.value,
            "independent_sources_count": 0,
            "has_conflict": False,
            "reasons": ["NO_EVIDENCE_SUPPLIED"],
            "is_calibrated_probability": False,
            "review_required": True,
        }

    # Deduplicate by authoritative source publisher so repeated copies are NOT double-counted
    unique_sources = {str(e.get("source") or "unknown").strip().lower() for e in evidence_items}
    verdicts = {str(e.get("verdict") or "").strip().upper() for e in evidence_items if e.get("verdict")}
    fresh_states = {str(e.get("freshness") or "UNKNOWN").strip().upper() for e in evidence_items}

    if len(verdicts) > 1 and ("MALICIOUS" in verdicts and "BENIGN" in verdicts):
        return {
            "category": ConfidenceCategory.CONFLICTING.value,
            "independent_sources_count": len(unique_sources),
            "has_conflict": True,
            "reasons": ["CONTRADICTORY_SOURCE_VERDICTS", f"UNIQUE_SOURCES:{len(unique_sources)}"],
            "is_calibrated_probability": False,
            "review_required": True,
        }

    if all(s in {"EXPIRED", "REVOKED"} for s in fresh_states):
        return {
            "category": ConfidenceCategory.LOW.value,
            "independent_sources_count": len(unique_sources),
            "has_conflict": False,
            "reasons": ["ALL_EVIDENCE_EXPIRED_OR_REVOKED"],
            "is_calibrated_probability": False,
            "review_required": True,
        }

    if len(unique_sources) >= 2 and "CURRENT" in fresh_states:
        cat = ConfidenceCategory.HIGH
        reasons = [f"INDEPENDENT_CORROBORATION:{len(unique_sources)}", "CURRENT_EVIDENCE_PRESENT"]
        rev = False
    elif len(unique_sources) == 1 and "CURRENT" in fresh_states:
        cat = ConfidenceCategory.MEDIUM
        reasons = ["SINGLE_CURRENT_SOURCE"]
        rev = False
    else:
        cat = ConfidenceCategory.LOW
        reasons = ["LIMITED_OR_STALE_EVIDENCE"]
        rev = True

    return {
        "category": cat.value,
        "independent_sources_count": len(unique_sources),
        "has_conflict": False,
        "reasons": reasons,
        "is_calibrated_probability": False,
        "review_required": rev,
    }
