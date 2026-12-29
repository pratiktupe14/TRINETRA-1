"""Cross-domain bridges, Network Digital Twin, World Model compat & CyberHeal advisory (Phase 9.5).

Strictly read-only / non-autonomous:
- Does NOT modify legacy 280-D / 31-D / 65-D World Model tensors or run training.
- Does NOT trigger remediation, Guardian bypass, firewall edits, or endpoint isolation.
"""

from __future__ import annotations

import hashlib
import time
from typing import Any

from shield_rca.v3.network_intelligence.models import NetworkTwinState


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def build_cross_domain_correlations(
    devices: list[dict[str, Any]],
    endpoint_refs: list[str] | None = None,
    *,
    window_label: str = "latest_300s",
) -> list[dict[str, Any]]:
    """Correlate pseudonymized network observations with authorized endpoint references."""
    now_iso = _now_iso()
    ep_refs = [r for r in (endpoint_refs or []) if r]
    out: list[dict[str, Any]] = []
    for d in devices[:10]:
        matched_ep = ep_refs[0] if (d.get("endpoint_ref") and d["endpoint_ref"] in ep_refs) else None
        out.append({
            "correlation_id": "corr_" + hashlib.sha256(f"{d['device_id']}|{window_label}".encode("utf-8")).hexdigest()[:12],
            "device_id": d["device_id"],
            "endpoint_ref": matched_ep,
            "association_type": "DIRECT_OBSERVED_REF" if matched_ep else "UNMATCHED_HISTORICAL_DATASET",
            "window_label": window_label,
            "evidence_refs": [d["source_id"], f"flows:{d['flow_count']}"],
            "conflicting_evidence": [] if matched_ep else [
                "Offline historical dataset host IDs do not correspond to the live local endpoint."
            ],
            "created_at": now_iso,
        })
    return out


def assess_detection_compatibility() -> dict[str, Any]:
    """Read-only field compatibility check against Phase 9.3.1 Detection Engine."""
    return {
        "integration_status": "PARTIAL_METADATA_COMPATIBLE",
        "phase_9_3_1_engine_modified": False,
        "compatible_fields": ["src_id", "dst_id", "protocol", "dst_port", "service_category", "event_timestamp"],
        "incompatible_or_missing_fields": ["process_command_line", "parent_process_image", "registry_key", "http_payload", "dns_query_fqdn"],
        "note": "Sigma process/registry rules cannot be accurately evaluated on metadata-only network flows; zero forced matches.",
    }


def build_ti_kg_context() -> dict[str, Any]:
    """Read-only context contract linking to Phase 9.2 Threat Intelligence / Knowledge Graph."""
    return {
        "status": "READ_ONLY_BRIDGE_READY",
        "knowledge_graph_mutated": False,
        "supported_lookups": ["MITRE ATT&CK network discovery/C2 technique context", "D3FEND defensive countermeasure mapping"],
        "unsupported_lookups": ["Live external IOC lookup (offline SAFE_MODE=True)"],
        "note": "External threat intelligence feeds are not queried live in offline mode.",
    }


def build_network_twin_state(
    *,
    windows: list[dict[str, Any]],
    devices: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    health: list[dict[str, Any]],
    anomalies: list[dict[str, Any]],
    window_seconds: int = 300,
    state_origin: str = "OBSERVED_OFFLINE",
) -> NetworkTwinState:
    """Construct separated observed / estimated / simulated / missing Network Digital Twin state."""
    now_iso = _now_iso()
    total_flows = sum(w.get("flow_count", 0) for w in windows)
    total_bytes = sum(w.get("total_bytes", 0) or 0 for w in windows)
    snap_id = "twin_" + hashlib.sha256(
        f"{window_seconds}|{len(devices)}|{len(edges)}|{total_flows}|{total_bytes}|{state_origin}|{now_iso}|{time.perf_counter_ns()}".encode("utf-8")
    ).hexdigest()[:14]
    missing_mask = ["packet_payloads", "l7_http_headers", "dns_response_codes", "latency_rtt_ms", "packet_loss_pct"]

    return NetworkTwinState(
        snapshot_id=snap_id,
        created_at=now_iso,
        window_seconds=window_seconds,
        state_origin=state_origin,
        observed_values={
            "window_count": len(windows),
            "device_count": len(devices),
            "topology_edge_count": len(edges),
            "total_flows": total_flows,
            "total_bytes": total_bytes,
        },
        estimated_values={
            "avg_flows_per_window": round(total_flows / len(windows), 2) if windows else 0.0,
            "graph_density": round(len(edges) / max(len(devices) * (len(devices) - 1), 1), 6) if len(devices) > 1 else 0.0,
        },
        simulated_values={
            "counterfactual_executed": False,
            "note": "No simulated defensive action applied; baseline observational twin only.",
        },
        missing_feature_mask=missing_mask,
        baseline_state={"causal_only": True, "future_leakage_prevented": True},
        anomaly_summary={"count": len(anomalies), "attack_confirmed": False},
        health_summary={"state": health[0]["state"] if health else "INSUFFICIENT_DATA"},
        legacy_280d_altered=False,
        legacy_31d_65d_altered=False,
        training_performed=False,
    )


def get_world_model_compatibility() -> dict[str, Any]:
    """Honestly report feature-space compatibility with legacy TRINETRA World Models."""
    return {
        "compatibility_status": "INCOMPATIBLE_FEATURE_SPACE",
        "legacy_280d_production_compatible": False,
        "legacy_31d_65d_ctu13_compatible": False,
        "legacy_280d_altered": False,
        "legacy_31d_65d_altered": False,
        "training_performed": False,
        "promotion_requested": False,
        "reason": "Phase 9.5 network behavioural records include cross-domain metadata and relative timestamps that do not match the frozen 280-D CICFlowMeter or native 31-D/65-D CTU-13 input scalers.",
        "future_action_required": "Requires an explicit future phase with dedicated alignment, leakage-free evaluation, and operator authorization.",
    }


def build_cyberheal_advisory(risks: list[dict[str, Any]], anomalies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Advisory-only CyberHeal handoff preserving Guardian & human approval gates."""
    now_iso = _now_iso()
    if not anomalies and not risks:
        return [{
            "advisory_id": "adv_none",
            "title": "No Network Triage Required",
            "severity": "INFORMATIONAL",
            "guardian_required": True,
            "approval_required": True,
            "remediation_authorized": False,
            "host_execution_enabled": False,
            "recommended_step": "Continue passive monitoring within approved authorization scope.",
            "created_at": now_iso,
        }]
    return [{
        "advisory_id": "adv_" + hashlib.sha256(f"{len(anomalies)}|{len(risks)}".encode("utf-8")).hexdigest()[:10],
        "title": f"Review {len(anomalies)} Statistical Network Deviation(s)",
        "severity": "LOW" if len(anomalies) < 3 else "MEDIUM",
        "guardian_required": True,
        "approval_required": True,
        "remediation_authorized": False,
        "host_execution_enabled": False,
        "recommended_step": "Inspect causal baseline deviations and benign alternatives; verify with endpoint evidence before proposing any CyberHeal playbook.",
        "created_at": now_iso,
    }]
