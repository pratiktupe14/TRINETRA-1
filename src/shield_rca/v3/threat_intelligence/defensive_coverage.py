"""Defensive control coverage classification with explicit denominators (Phase 9.2).

Strictly distinguishes DOCUMENTED (D3FEND) vs IMPLEMENTED (TRINETRA) vs
FIXTURE_VALIDATED vs OPERATIONALLY_VALIDATED. Never fabricates an overall score.
"""

from __future__ import annotations

from typing import Any

from shield_rca.v3.threat_intelligence.models import ControlCoverageState

# Honest, evidence-backed TRINETRA defensive control registry snapshot
TRINETRA_CONTROL_REGISTRY: list[dict[str, Any]] = [
    {"control_id": "CTRL-NET-001", "name": "Passive Flow Telemetry & Monitoring", "d3fend_ref": "D3-NTA", "status": ControlCoverageState.FIXTURE_VALIDATED.value, "limitation": "Live Wi-Fi capture verified in bounded sessions only; no autonomous blocking."},
    {"control_id": "CTRL-NET-002", "name": "Firewall Policy Management (Lab)", "d3fend_ref": "D3-ITF", "status": ControlCoverageState.FIXTURE_VALIDATED.value, "limitation": "Physical-host firewall changes remain HOST_DISABLED."},
    {"control_id": "CTRL-MAL-001", "name": "Offline Malware Hash Metadata Lookup", "d3fend_ref": "D3-FH", "status": ControlCoverageState.IMPLEMENTED.value, "limitation": "Metadata-only 10k sample; never deletes or quarantines host files automatically."},
    {"control_id": "CTRL-CODE-001", "name": "AST SAST, Secret Detection & SBOM", "d3fend_ref": "D3-SCA", "status": ControlCoverageState.FIXTURE_VALIDATED.value, "limitation": "No auto-patching; human review required."},
    {"control_id": "CTRL-VULN-001", "name": "Multi-Source Advisory & VEX Applicability", "d3fend_ref": "D3-VA", "status": ControlCoverageState.IMPLEMENTED.value, "limitation": "3/25 NVD annual files processed; OSV/Vulnrichment bounded samples."},
    {"control_id": "CTRL-GOV-001", "name": "Guardian Authorization & Safe Mode Gate", "d3fend_ref": "D3-AC", "status": ControlCoverageState.OPERATIONALLY_VALIDATED.value, "limitation": "SAFE_MODE=True; Level 4 autonomy DESIGN_ONLY_DISABLED."},
    {"control_id": "CTRL-AUT-001", "name": "Autonomous Host Remediation", "d3fend_ref": "D3-IH", "status": ControlCoverageState.UNAVAILABLE.value, "limitation": "Intentionally HOST_DISABLED."},
]


def summarize_defensive_coverage(d3fend_techniques_documented: int) -> dict[str, Any]:
    by_state: dict[str, int] = {}
    for c in TRINETRA_CONTROL_REGISTRY:
        by_state[c["status"]] = by_state.get(c["status"], 0) + 1
    return {
        "d3fend_entities_documented": d3fend_techniques_documented,
        "trinetra_controls_total": len(TRINETRA_CONTROL_REGISTRY),
        "counts_by_state": by_state,
        "controls": TRINETRA_CONTROL_REGISTRY,
        "overall_protection_score_computed": False,
        "note": "A documented MITRE D3FEND mapping does NOT imply operational endpoint protection. No unsupported overall score is computed.",
    }
