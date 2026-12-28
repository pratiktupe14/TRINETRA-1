"""Schema registry for TRINETRA v3.0 data engineering (Phase 9.0D).

Strictly keeps existing v1/v2 Domain A (280-D) and Domain B (31-D/65-D) model
schemas separate from new v3 analytical Parquet schemas.
"""

from __future__ import annotations

from typing import Any

SCHEMA_VERSION = "3.0.0"

V3_SCHEMA_REGISTRY: dict[str, dict[str, Any]] = {
    "v1_domain_a_280d": {
        "schema_id": "v1_domain_a_280d",
        "version": "1.0.0",
        "domain": "DOMAIN_A_LEGACY",
        "feature_dim": 280,
        "compatible_with_v3_parquet": False,
        "notes": "Frozen production StateResidualDynamicsModel zero-IP representation (150+48+66+6+10).",
    },
    "v1_domain_b_ctu13": {
        "schema_id": "v1_domain_b_ctu13",
        "version": "1.0.0",
        "domain": "DOMAIN_B_LEGACY",
        "feature_dim": 65,
        "compatible_with_v3_parquet": False,
        "notes": "Isolated native Argus CTU-13 representation (world_model_280d_compatible=False).",
    },
    "v3_network_flow": {
        "schema_id": "v3_network_flow",
        "version": SCHEMA_VERSION,
        "domain": "NETWORK_SECURITY",
        "columns": [
            ("timestamp", "string"),
            ("src_role", "string"),
            ("dst_port", "int64"),
            ("protocol", "string"),
            ("flow_duration_ms", "float64"),
            ("bytes_total", "int64"),
            ("packets_total", "int64"),
            ("label", "string"),
            ("source_dataset", "string"),
        ],
        "ml_task": "classification / temporal_prediction",
    },
    "v3_identity_event": {
        "schema_id": "v3_identity_event",
        "version": SCHEMA_VERSION,
        "domain": "IDENTITY_SECURITY",
        "columns": [
            ("time_epoch", "int64"),
            ("source_user", "string"),
            ("dest_user", "string"),
            ("source_host", "string"),
            ("dest_host", "string"),
            ("auth_type", "string"),
            ("logon_type", "string"),
            ("status", "string"),
            ("is_redteam", "bool"),
        ],
        "ml_task": "anomaly_detection / identity_intelligence",
    },
    "v3_system_log": {
        "schema_id": "v3_system_log",
        "version": SCHEMA_VERSION,
        "domain": "SYSTEM_INTELLIGENCE",
        "columns": [
            ("line_no", "int64"),
            ("raw_timestamp", "string"),
            ("component", "string"),
            ("severity", "string"),
            ("message", "string"),
            ("source_dataset", "string"),
        ],
        "ml_task": "anomaly_detection / failure_prediction",
    },
    "v3_vuln_advisory": {
        "schema_id": "v3_vuln_advisory",
        "version": SCHEMA_VERSION,
        "domain": "VULNERABILITY_INTELLIGENCE",
        "columns": [
            ("vuln_id", "string"),
            ("source", "string"),
            ("published_at", "string"),
            ("vendor_or_ecosystem", "string"),
            ("product_or_package", "string"),
            ("severity_or_score", "float64"),
            ("kev_listed", "bool"),
        ],
        "ml_task": "knowledge_base (NOT supervised ML training)",
    },
    "v3_threat_knowledge": {
        "schema_id": "v3_threat_knowledge",
        "version": SCHEMA_VERSION,
        "domain": "THREAT_INTELLIGENCE",
        "columns": [
            ("object_id", "string"),
            ("object_type", "string"),
            ("name", "string"),
            ("framework", "string"),
            ("source_dataset", "string"),
        ],
        "ml_task": "knowledge_base (NOT supervised ML training)",
    },
}


def list_schemas() -> list[dict[str, Any]]:
    return list(V3_SCHEMA_REGISTRY.values())
