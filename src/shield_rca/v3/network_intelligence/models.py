"""Versioned contracts & enums for TRINETRA v3.0 Phase 9.5 Network Intelligence."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class OperatingMode(str, Enum):
    OFFLINE_DATASET = "OFFLINE_DATASET"
    CONTROLLED_FIXTURE = "CONTROLLED_FIXTURE"
    AUTHORIZED_PASSIVE_METADATA = "AUTHORIZED_PASSIVE_METADATA"


class DatasetClassification(str, Enum):
    COMPLETE_DATASET = "COMPLETE_DATASET"
    PREPROCESSED_SUBSET = "PREPROCESSED_SUBSET"
    PARTIAL_DATASET = "PARTIAL_DATASET"
    EXTERNAL_REFERENCE = "EXTERNAL_REFERENCE"
    MISSING = "MISSING"
    QUARANTINED = "QUARANTINED"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"


class AuthState(str, Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    EMERGENCY_STOPPED = "EMERGENCY_STOPPED"


ALLOWED_NET_AUTH_TRANSITIONS: dict[AuthState, set[AuthState]] = {
    AuthState.DRAFT: {AuthState.ACTIVE, AuthState.REVOKED},
    AuthState.ACTIVE: {AuthState.PAUSED, AuthState.STOPPED, AuthState.EXPIRED, AuthState.REVOKED, AuthState.EMERGENCY_STOPPED},
    AuthState.PAUSED: {AuthState.ACTIVE, AuthState.STOPPED, AuthState.EXPIRED, AuthState.REVOKED, AuthState.EMERGENCY_STOPPED},
    AuthState.STOPPED: {AuthState.ACTIVE, AuthState.REVOKED},
    AuthState.EXPIRED: {AuthState.REVOKED},
    AuthState.REVOKED: set(),
    AuthState.EMERGENCY_STOPPED: {AuthState.REVOKED},
}


class DeviceClassification(str, Enum):
    MANAGED_ENDPOINT = "MANAGED_ENDPOINT"
    AUTHORIZED_DEVICE = "AUTHORIZED_DEVICE"
    OBSERVED_DEVICE = "OBSERVED_DEVICE"
    UNKNOWN_DEVICE = "UNKNOWN_DEVICE"
    HISTORICAL_DEVICE = "HISTORICAL_DEVICE"
    SIMULATED_DEVICE = "SIMULATED_DEVICE"


class RiskLevel(str, Enum):
    INFORMATIONAL = "INFORMATIONAL"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


AGGREGATION_WINDOWS_S: tuple[int, ...] = (10, 60, 300, 900, 3600)


class NetworkFlowRecord(BaseModel):
    schema_version: str = "network-flow-v3.0"
    observation_id: str
    flow_id: str
    source_id: str
    dataset_version: str = "v1"
    event_timestamp: float | None = None
    event_timestamp_iso: str | None = None
    ingestion_timestamp: str
    src_id: str
    dst_id: str
    protocol: str = "UNKNOWN"
    service_category: str = "UNKNOWN"
    direction: str = "UNKNOWN"
    duration_s: float | None = None
    packets: int | None = None
    bytes_total: int | None = None
    bytes_in: int | None = None
    bytes_out: int | None = None
    src_port: int | None = None
    dst_port: int | None = None
    connection_state: str = "UNKNOWN"
    missing_fields: list[str] = Field(default_factory=list)
    quality_flags: list[str] = Field(default_factory=list)
    authorization_id: str = ""
    privacy_class: str = "PSEUDONYMOUS_METADATA_ONLY"


class NetworkTwinState(BaseModel):
    schema_version: str = "network-twin-v3.0"
    snapshot_id: str
    created_at: str
    window_seconds: int = 300
    state_origin: str = "OBSERVED_OFFLINE"  # OBSERVED_OFFLINE | SIMULATED | MIXED
    observed_values: dict[str, Any] = Field(default_factory=dict)
    estimated_values: dict[str, Any] = Field(default_factory=dict)
    simulated_values: dict[str, Any] = Field(default_factory=dict)
    missing_feature_mask: list[str] = Field(default_factory=list)
    baseline_state: dict[str, Any] = Field(default_factory=dict)
    anomaly_summary: dict[str, Any] = Field(default_factory=dict)
    health_summary: dict[str, Any] = Field(default_factory=dict)
    legacy_280d_altered: bool = False
    legacy_31d_65d_altered: bool = False
    training_performed: bool = False
