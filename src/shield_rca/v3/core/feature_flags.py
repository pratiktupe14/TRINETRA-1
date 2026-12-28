"""Centralized feature flags for TRINETRA v3.0 (Phase 9.0B).

Feature flags NEVER authorize physical-host remediation or bypass Guardian policies.
"""

from __future__ import annotations

from dataclasses import dataclass

from shield_rca.v3.core.config import V3Config


@dataclass(frozen=True)
class FeatureFlag:
    flag_id: str
    name: str
    enabled: bool
    authorization_granted: bool
    scope: str
    safety_note: str

    def to_dict(self) -> dict:
        return {
            "flag_id": self.flag_id,
            "name": self.name,
            "enabled": self.enabled,
            "authorization_granted": self.authorization_granted,
            "scope": self.scope,
            "safety_note": self.safety_note,
        }


def get_feature_flags(config: V3Config) -> list[FeatureFlag]:
    v3 = config.v3_enabled
    return [
        FeatureFlag("v3_foundation", "V3 Runtime Foundation", v3, True, "READ_ONLY", "Safe metadata & config API."),
        FeatureFlag("v3_dataset_registry", "Dataset Registry", v3, True, "READ_ONLY", "Never extracts archives or runs dataset code."),
        FeatureFlag("v3_dataset_verify", "Bounded Dataset Verification", v3, False, "OPERATOR_AUTH_REQUIRED", "Requires local operator token."),
        FeatureFlag("v3_resource_monitor", "Resource Monitor", v3, True, "READ_ONLY", "Lightweight RAM/CPU/disk/GPU checks."),
        FeatureFlag("v3_capability_registry", "Capability Registry", v3, True, "READ_ONLY", "Reflects real runtime availability."),
        FeatureFlag("v3_postgresql_adapter", "PostgreSQL Adapter", False, False, "PLANNED", "Reserved for Phase 9.0C."),
        FeatureFlag("v3_duckdb_parquet", "DuckDB & Parquet Engine", False, False, "PLANNED", "Reserved for Phase 9.0D."),
        FeatureFlag("v3_gpu_neural_training", "Neural GPU Training", False, False, "DEFERRED_RESOURCE_GATE", "Requires >=4 GB free RAM & >=15 GB C: free."),
        FeatureFlag("v3_host_remediation", "Physical-Host Remediation", False, False, "HOST_DISABLED", "Locked by SAFE_MODE=True."),
        FeatureFlag("v3_level4_autonomy", "Level 4 Autonomous Defence", False, False, "DESIGN_ONLY_DISABLED", "Cannot be enabled by feature flag."),
    ]
