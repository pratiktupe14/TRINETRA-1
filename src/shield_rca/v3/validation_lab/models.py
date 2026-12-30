"""Typed Pydantic v2 contracts for TRINETRA v3.0 Phase 9.19 Validation Laboratory."""

from __future__ import annotations

import time
from typing import Any

from pydantic import BaseModel, Field

from .config import EvidenceClass, ReadinessState, VerificationStatus


class ProviderRecord(BaseModel):
    provider_id: str
    name: str
    installed: bool
    supported_on_host_os: bool
    version: str = "N/A"
    readiness: ReadinessState
    notes: str = ""


class GuestProfile(BaseModel):
    guest_id: str
    name: str
    os_family: str
    os_version: str
    provider: str = "UNASSIGNED"
    allocated_cpus: int
    allocated_ram_gb: float
    virtual_disk_gb: float
    image_provenance: str = "OFFICIAL_MEDIA_NOT_DOWNLOADED"
    image_present: bool = False
    snapshot_ref: str = "NONE"
    network_mode: str = "DISCONNECTED"
    external_connectivity: bool = False
    host_drive_sharing: bool = False
    shared_folders: bool = False
    clipboard_sharing: bool = False
    drag_and_drop: bool = False
    approval_status: str = "OPERATOR_APPROVAL_REQUIRED"
    verification_status: str = "GUEST_UNAVAILABLE"
    resource_state: ReadinessState = ReadinessState.GUEST_IMAGE_MISSING


class SnapshotMeta(BaseModel):
    snapshot_id: str
    guest_id: str
    role: str
    exists: bool = False
    estimated_size_gb: float = 0.0
    checksum_sha256: str = ""
    approval_required: bool = True
    is_user_owned_vm: bool = False
    created_at: float = Field(default_factory=time.time)


class FixtureRecord(BaseModel):
    fixture_id: str
    fixture_type: str
    description: str
    relative_name: str
    evidence_class: EvidenceClass = EvidenceClass.CONTROLLED_FIXTURE
    baseline_sha256: str = ""
    disposable: bool = True


class LabExperimentRow(BaseModel):
    id: str
    group: str
    required_env: str
    actual_env: str
    evidence_class: str
    title: str
    expected: str
    actual: str
    status: str
    verification_evidence: str = ""
    duration_ms: float = 0.0
    rss_mb: float = 0.0
    blocker_reason: str = ""
