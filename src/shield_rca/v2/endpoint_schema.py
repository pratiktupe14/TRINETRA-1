"""Unified Versioned Endpoint State Schema for TRINETRA v2.0 (Phase 7.0).

Strictly separated from the existing 280-D Network World Model state space
(`network_280d_compatible = False`). Does not alter any v1.0 model dimensions,
preprocessing artifacts, or checkpoint contracts.
"""

from __future__ import annotations

import json
import time
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ENDPOINT_SCHEMA_VERSION = "2.0.0"


class CollectionPermissionStatus(str, Enum):
    GRANTED = "GRANTED"
    READ_ONLY = "READ_ONLY"
    PARTIAL = "PARTIAL"
    DENIED = "DENIED"
    NOT_CONFIGURED = "NOT_CONFIGURED"


class EvidenceProvenance(str, Enum):
    LOCAL_READ_ONLY_AGENT = "LOCAL_READ_ONLY_AGENT"
    SIMULATED_LAB = "SIMULATED_LAB"
    SYNTHETIC_FIXTURE = "SYNTHETIC_FIXTURE"
    WINDOWS_SECURITY_EVENTLOG = "WINDOWS_SECURITY_EVENTLOG"
    OS_TELEMETRY_API = "OS_TELEMETRY_API"


class DeviceIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str = Field(..., min_length=3, max_length=128)
    hostname_hash: str = Field(..., min_length=8, max_length=128, description="Pseudonymized/hashed hostname")
    asset_criticality: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL", "UNKNOWN"] = "UNKNOWN"
    role: str = Field(default="WORKSTATION", max_length=64)
    managed_scope: Literal["SIMULATED", "ISOLATED_LAB", "AUTHORIZED_LOCAL"] = "SIMULATED"


class OSInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    family: Literal["WINDOWS", "LINUX", "MACOS", "UNKNOWN"] = "UNKNOWN"
    version: str = Field(default="UNKNOWN", max_length=128)
    build: str = Field(default="UNKNOWN", max_length=64)
    architecture: str = Field(default="UNKNOWN", max_length=32)


class ProcessMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pid: int = Field(..., ge=0)
    ppid: int | None = Field(default=None, ge=0)
    name: str = Field(..., min_length=1, max_length=256)
    signed: bool | None = None
    integrity_level: Literal["LOW", "MEDIUM", "HIGH", "SYSTEM", "UNKNOWN"] = "UNKNOWN"
    cpu_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    memory_mb: float | None = Field(default=None, ge=0.0)


class ServiceHealth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_name: str = Field(..., min_length=1, max_length=128)
    status: Literal["RUNNING", "STOPPED", "DEGRADED", "UNKNOWN"] = "UNKNOWN"
    start_type: Literal["AUTOMATIC", "MANUAL", "DISABLED", "UNKNOWN"] = "UNKNOWN"


class FileIntegrityEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path_ref: str = Field(..., min_length=1, max_length=512, description="Sanitized/relative path reference")
    event_type: Literal["CREATED", "MODIFIED", "DELETED", "PERMISSION_CHANGED", "HASH_MISMATCH"]
    expected_sha256: str | None = Field(default=None, max_length=64)
    observed_sha256: str | None = Field(default=None, max_length=64)
    severity: Literal["INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"] = "INFO"


class NetworkConnectionMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    protocol: Literal["TCP", "UDP", "ICMP", "OTHER"] = "TCP"
    local_port: int = Field(..., ge=0, le=65535)
    remote_port: int = Field(..., ge=0, le=65535)
    state: str = Field(default="UNKNOWN", max_length=32)
    direction: Literal["INBOUND", "OUTBOUND", "LOOPBACK", "UNKNOWN"] = "UNKNOWN"
    pid: int | None = Field(default=None, ge=0)


class AntivirusStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine_name: str = Field(default="UNKNOWN", max_length=128)
    enabled: bool | None = None
    real_time_protection: bool | None = None
    definitions_age_hours: float | None = Field(default=None, ge=0.0)
    quarantine_count: int = Field(default=0, ge=0)


class FirewallStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine_name: str = Field(default="UNKNOWN", max_length=128)
    enabled: bool | None = None
    active_rule_count: int | None = Field(default=None, ge=0)
    default_inbound_policy: Literal["ALLOW", "BLOCK", "UNKNOWN"] = "UNKNOWN"


class SecurityEventMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(..., min_length=1, max_length=64)
    source: str = Field(..., min_length=1, max_length=128)
    severity: Literal["INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"] = "INFO"
    category: str = Field(default="GENERAL", max_length=64)
    summary: str = Field(..., max_length=512)

    @field_validator("summary")
    @classmethod
    def _minimize_sensitive_data(cls, v: str) -> str:
        low = v.lower()
        for tok in ("password=", "passwd=", "bearer ", "keystroke", "browser_cookie", "private_key", "secret_key="):
            if tok in low:
                raise ValueError(f"Sensitive data pattern '{tok.strip()}' disallowed in endpoint telemetry summary.")
        return v


class InstalledSoftwareMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=256)
    version: str = Field(default="UNKNOWN", max_length=128)
    publisher: str = Field(default="UNKNOWN", max_length=256)
    ecosystem: Literal["OS_APP", "PYTHON", "NODE", "SYSTEM_PACKAGE", "UNKNOWN"] = "UNKNOWN"


class ResourceUtilization(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cpu_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    ram_used_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    ram_available_gb: float | None = Field(default=None, ge=0.0)
    disk_c_free_gb: float | None = Field(default=None, ge=0.0)
    disk_d_free_gb: float | None = Field(default=None, ge=0.0)


class EndpointStateRecord(BaseModel):
    """Canonical versioned endpoint telemetry contract for TRINETRA v2.0."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default=ENDPOINT_SCHEMA_VERSION)
    network_280d_compatible: Literal[False] = False
    collected_at_ts: float = Field(default_factory=time.time, gt=0.0)
    provenance: EvidenceProvenance = EvidenceProvenance.SIMULATED_LAB
    permission_status: CollectionPermissionStatus = CollectionPermissionStatus.READ_ONLY

    device_identity: DeviceIdentity
    os_info: OSInfo = Field(default_factory=OSInfo)
    processes: list[ProcessMetadata] = Field(default_factory=list)
    services: list[ServiceHealth] = Field(default_factory=list)
    file_integrity_events: list[FileIntegrityEvent] = Field(default_factory=list)
    network_connections: list[NetworkConnectionMeta] = Field(default_factory=list)
    antivirus_status: AntivirusStatus = Field(default_factory=AntivirusStatus)
    firewall_status: FirewallStatus = Field(default_factory=FirewallStatus)
    installed_software: list[InstalledSoftwareMeta] = Field(default_factory=list)
    security_events: list[SecurityEventMeta] = Field(default_factory=list)
    resource_utilization: ResourceUtilization = Field(default_factory=ResourceUtilization)
    missing_features: list[str] = Field(default_factory=list)

    @field_validator("schema_version")
    @classmethod
    def _validate_version(cls, v: str) -> str:
        if not v.startswith("2."):
            raise ValueError(f"Unsupported endpoint schema version '{v}'; expected '2.x.y'.")
        return v

    @model_validator(mode="after")
    def _ensure_missing_feature_consistency(self) -> "EndpointStateRecord":
        if self.permission_status == CollectionPermissionStatus.DENIED and not self.missing_features:
            self.missing_features.append("permission_denied_all_collectors")
        return self


def export_endpoint_state_json_schema(output_path: Path | None = None) -> dict[str, Any]:
    """Export JSON Schema for EndpointStateRecord."""
    schema = EndpointStateRecord.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "TRINETRA v2.0 Endpoint State Schema"
    schema["x-network-280d-compatible"] = False
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return schema
