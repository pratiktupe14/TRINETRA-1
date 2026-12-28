"""Versioned dataset contracts for TRINETRA v3.0."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import Field

from shield_rca.v3.contracts.base import V3ContractBase


class DatasetCategory(str, Enum):
    NETWORK_SECURITY = "NETWORK_SECURITY"
    IDENTITY_SECURITY = "IDENTITY_SECURITY"
    SYSTEM_INTELLIGENCE = "SYSTEM_INTELLIGENCE"
    CODE_SECURITY = "CODE_SECURITY"
    VULNERABILITY_INTELLIGENCE = "VULNERABILITY_INTELLIGENCE"
    THREAT_INTELLIGENCE = "THREAT_INTELLIGENCE"
    DETECTION_RULES = "DETECTION_RULES"
    DEFENSIVE_INTERVENTION = "DEFENSIVE_INTERVENTION"
    RECOVERY_OUTCOME = "RECOVERY_OUTCOME"
    AUTHORIZED_TELEMETRY = "AUTHORIZED_TELEMETRY"


class AvailabilityStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    MISSING = "MISSING"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    VERIFIED = "VERIFIED"
    CORRUPTED = "CORRUPTED"
    INCOMPLETE_DOWNLOAD = "INCOMPLETE_DOWNLOAD"
    UNCONFIRMED_DOWNLOAD = "UNCONFIRMED_DOWNLOAD"
    EXTERNAL_REFERENCE = "EXTERNAL_REFERENCE"
    PLANNED_NOT_GENERATED = "PLANNED_NOT_GENERATED"
    QUARANTINED = "QUARANTINED"
    UNSUPPORTED = "UNSUPPORTED"
    STALE_MANIFEST = "STALE_MANIFEST"
    ACCESS_DENIED = "ACCESS_DENIED"


class DatasetRecordContract(V3ContractBase):
    dataset_id: str = Field(..., min_length=1, max_length=128)
    display_name: str = Field(..., min_length=1, max_length=256)
    category: str
    classification: str = "UNKNOWN"
    version: str = "UNKNOWN"
    source_name: str = "UNKNOWN"
    provenance: str = "UNKNOWN"
    relative_path: str = ""
    format: str = "UNKNOWN"
    compressed_size_bytes: int | None = Field(default=None, ge=0)
    extracted_size_bytes: int | None = Field(default=None, ge=0)
    record_count: int | None = Field(default=None, ge=0)
    feature_count: int | None = Field(default=None, ge=0)
    timestamp_available: bool | None = None
    label_available: bool | None = None
    label_quality: str = "UNKNOWN"
    checksum_sha256: str | None = None
    checksum_source: str = "UNKNOWN"
    archive_integrity_status: str = "UNKNOWN"
    schema_validation_status: str = "UNKNOWN"
    license_status: str = "UNKNOWN"
    research_use_status: str = "UNKNOWN"
    commercial_use_status: str = "UNKNOWN"
    training_eligible: bool = False
    validation_eligible: bool = False
    testing_eligible: bool = False
    associated_modules: list[str] = Field(default_factory=list)
    last_checked_at: str | None = None
    availability_status: str = AvailabilityStatus.MISSING.value
    limitations: str = ""
    verification_evidence: str = ""


class DatasetValidationResult(V3ContractBase):
    dataset_id: str
    valid: bool
    checks: dict[str, Any] = Field(default_factory=dict)
    issues: list[str] = Field(default_factory=list)


class DatasetIntegrityResult(V3ContractBase):
    relative_path: str
    size_bytes: int | None = Field(default=None, ge=0)
    sha256: str | None = None
    expected_sha256: str | None = None
    checksum_match: bool | None = None
    archive_crc_status: str = "UNKNOWN"
    html_error_page: bool = False
    empty_file: bool = False
    status: str = "UNKNOWN"
    checked_at: str
