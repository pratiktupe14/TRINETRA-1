"""Versioned resource, capability, health & storage contracts for TRINETRA v3.0."""

from __future__ import annotations

from typing import Any

from pydantic import Field

from shield_rca.v3.contracts.base import V3ContractBase


class ResourceSnapshot(V3ContractBase):
    measured_at: str
    total_ram_gb: float | None = Field(default=None, ge=0)
    available_ram_gb: float | None = Field(default=None, ge=0)
    ram_percent: float | None = Field(default=None, ge=0, le=100)
    cpu_percent: float | None = Field(default=None, ge=0, le=100)
    physical_cores: int | None = Field(default=None, ge=1)
    logical_cores: int | None = Field(default=None, ge=1)
    process_rss_mb: float | None = Field(default=None, ge=0)
    system_drive_free_gb: float | None = Field(default=None, ge=0)
    dataset_drive_free_gb: float | None = Field(default=None, ge=0)
    gpu: dict[str, Any] = Field(default_factory=dict)
    running_v3_jobs: int = Field(default=0, ge=0)
    verification_queue_length: int = Field(default=0, ge=0)


class ResourceDecision(V3ContractBase):
    profile_id: str
    description: str = ""
    decision: str
    reason: str
    recommended_action: str
    measured: dict[str, Any] = Field(default_factory=dict)
    required: dict[str, Any] = Field(default_factory=dict)
    measured_at: str


class SystemCapability(V3ContractBase):
    capability_id: str
    name: str
    description: str
    implementation: str
    availability: str
    dependencies: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    required_datasets: list[str] = Field(default_factory=list)
    safety_restrictions: str = ""
    planned_phase: str = ""
    last_verified: str = ""
    evidence_source: str = ""


class FeatureFlagState(V3ContractBase):
    flag_id: str
    name: str
    enabled: bool
    authorization_granted: bool
    scope: str
    safety_note: str


class FoundationHealth(V3ContractBase):
    status: str
    version: str
    phase: str
    safe_mode: bool
    host_execution_disabled: bool
    autonomous_production_remediation: bool
    active_jobs: int = Field(ge=0)
    capabilities_total: int = Field(ge=0)
    capabilities_operational: int = Field(ge=0)
    capabilities_disabled: int = Field(ge=0)
    datasets_total: int = Field(ge=0)
    datasets_available: int = Field(ge=0)
    datasets_missing: int = Field(ge=0)
    warnings: list[str] = Field(default_factory=list)
    checked_at: str


class StorageLocation(V3ContractBase):
    key: str
    label: str
    configured: bool
    exists: bool
    read_only: bool
    free_bytes: int | None = Field(default=None, ge=0)
    total_bytes: int | None = Field(default=None, ge=0)
    status: str


class ResearchEvidence(V3ContractBase):
    evidence_id: str
    source: str
    summary: str
    metrics: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
