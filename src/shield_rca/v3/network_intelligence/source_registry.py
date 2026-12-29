"""Honest Network Dataset Source Registry (Phase 9.5 Task 5).

Distinguishes COMPLETE_DATASET, PREPROCESSED_SUBSET, PARTIAL_DATASET, and MISSING.
Never labels preprocessed CICIoT2023 / Edge-IIoTset .rar files as complete raw datasets!
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from shield_rca.v3.network_intelligence.models import DatasetClassification


def audit_network_sources(dataset_root: Path | None) -> list[dict[str, Any]]:
    specs = [
        (
            "lanl_flows",
            "LANL Unified Network Flows",
            "02_identity_security/lanl/network_flows/flows.txt.gz",
            "GZIP_CSV",
            DatasetClassification.COMPLETE_DATASET.value,
            ["temporal_aggregation", "passive_asset_inventory", "topology_graph", "behavioural_baselines"],
            ["payload_inspection", "absolute_wallclock_timestamps"],
            {"timestamp_type": "relative_seconds", "streaming_only": True, "license": "LANL Open Research"},
        ),
        (
            "lanl_dns",
            "LANL Unified DNS Lookups",
            "02_identity_security/lanl/dns/dns.txt.gz",
            "GZIP_CSV",
            DatasetClassification.COMPLETE_DATASET.value,
            ["dns_aggregate_intelligence", "unique_target_tracking", "baseline_deviation"],
            ["dns_response_codes", "dns_payloads", "raw_fqdn_reputation"],
            {"timestamp_type": "relative_seconds", "streaming_only": True, "license": "LANL Open Research"},
        ),
        (
            "ctu13_scenario1",
            "CTU-13 Scenario 1 (Neris)",
            "01_network_security/ctu13/CTU-13-Dataset/1/capture20110810.binetflow",
            "BINETFLOW_CSV",
            DatasetClassification.PARTIAL_DATASET.value,
            ["flow_normalization", "replay_validation", "labelled_benchmark"],
            ["full_13_scenario_generalization", "live_endpoint_monitoring"],
            {"scenario": "1 of 13", "has_labels": True, "license": "CC-BY-4.0"},
        ),
        (
            "ciciot2023_preprocessed",
            "CICIoT2023 Preprocessed FL Subset (.rar)",
            "01_network_security/cic_iot2023/df_FL_CICIoT2023_6_classes.rar",
            "RAR_PREPROCESSED",
            DatasetClassification.PREPROCESSED_SUBSET.value,
            ["iot_label_distribution", "feature_compatibility_audit"],
            ["raw_pcap_replay", "device_identity_reconstruction", "temporal_sequence_baselines"],
            {"binary_subset_present": True, "complete_raw_dataset": False, "note": "Preprocessed FL archive ONLY — NOT full original CICIoT2023."},
        ),
        (
            "edge_iiotset_preprocessed",
            "Edge-IIoTset Preprocessed FL Subset (.rar)",
            "01_network_security/edge_iiotset/df_FL_Edge-IIoTset_6_classes.rar",
            "RAR_PREPROCESSED",
            DatasetClassification.PREPROCESSED_SUBSET.value,
            ["iot_label_distribution", "feature_compatibility_audit"],
            ["raw_pcap_replay", "device_identity_reconstruction", "temporal_sequence_baselines"],
            {"binary_subset_present": True, "complete_raw_dataset": False, "note": "Preprocessed FL archive ONLY — NOT full original Edge-IIoTset."},
        ),
    ]
    out: list[dict[str, Any]] = []
    for sid, name, rel, fmt, cls, sup, unsup, det in specs:
        p = (dataset_root / rel) if dataset_root else None
        exists = bool(p and p.exists())
        out.append({
            "source_id": sid,
            "display_name": name,
            "classification": cls if exists else DatasetClassification.MISSING.value,
            "relative_path": rel,
            "format": fmt,
            "size_bytes": p.stat().st_size if exists and p else 0,
            "integrity_status": "VERIFIED_PRESENT" if exists else "MISSING",
            "supported_purposes": sup,
            "unsupported_purposes": unsup,
            "details": det,
        })
    return out
