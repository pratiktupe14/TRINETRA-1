"""Typed Pydantic v2 contracts for TRINETRA v3.0 Phase 9.13 Backup & DR."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from pydantic import BaseModel, Field

from .config import (
    BackupType,
    EncryptionStatus,
    RepositoryType,
    SCHEMA_VERSION,
    SourceType,
    StorageClassification,
    VerificationStatus,
)


def compute_canonical_hash(payload: dict[str, Any], exclude: tuple[str, ...] = ("plan_hash", "manifest_integrity_reference")) -> str:
    clean = {k: v for k, v in payload.items() if k not in exclude}
    return hashlib.sha256(json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


class BackupSourceSpec(BaseModel):
    source_id: str
    source_type: SourceType
    environment_type: str = "DISPOSABLE_FIXTURE"
    fixture_id: str
    source_path: str
    owner_reference: str = "trinetra_research_harness"
    authorization_reference: str = "AUTH_DISPOSABLE_FIXTURE_ONLY"
    data_classification: str = "SYNTHETIC_RESEARCH"
    estimated_size: int = 0
    backup_policy: str = "POLICY_STANDARD_DISPOSABLE"
    retention_policy: str = "RET_KEEP_LAST_3"
    encryption_policy: str = "OPTIONAL_AES256_GCM"
    verification_policy: str = "CHECKSUM_PLUS_ISOLATED_RESTORE"
    registration_timestamp: float = Field(default_factory=time.time)
    schema_version: str = SCHEMA_VERSION


class RepositorySpec(BaseModel):
    repository_id: str
    repository_type: RepositoryType
    provider_status: str = "AVAILABLE"  # AVAILABLE | UNCONFIGURED | SIMULATED
    storage_classification: StorageClassification = StorageClassification.LOCAL_SAME_DRIVE
    immutability_status: StorageClassification = StorageClassification.IMMUTABILITY_UNVERIFIED
    path_reference: str | None = None
    encryption_supported: bool = True
    off_device: bool = False
    offline_capable: bool = False
    schema_version: str = SCHEMA_VERSION


class BackupManifest(BaseModel):
    backup_id: str
    source_id: str
    repository_id: str
    backup_type: BackupType
    parent_reference: str | None = None
    creation_timestamp: float = Field(default_factory=time.time)
    source_version: int = 1
    file_count: int = 0
    original_size: int = 0
    stored_size: int = 0
    relative_paths: list[str] = Field(default_factory=list)
    file_checksums: dict[str, str] = Field(default_factory=dict)
    created_files: list[str] = Field(default_factory=list)
    modified_files: list[str] = Field(default_factory=list)
    deleted_files: list[str] = Field(default_factory=list)
    renamed_files: dict[str, str] = Field(default_factory=dict)
    unchanged_files: list[str] = Field(default_factory=list)
    chain_dependencies: list[str] = Field(default_factory=list)
    encryption_status: EncryptionStatus = EncryptionStatus.DISABLED
    key_id: str | None = None
    verification_status: VerificationStatus = VerificationStatus.PENDING
    retention_status: str = "ACTIVE"
    protected: bool = False
    legal_hold: bool = False
    manifest_integrity_reference: str = ""
    manifest_hmac_hex: str = ""
    schema_version: str = SCHEMA_VERSION


class RetentionPolicySpec(BaseModel):
    policy_id: str
    max_versions: int = 5
    max_repo_bytes: int = 500 * 1024 * 1024
    keep_daily: int = 7
    keep_weekly: int = 4
    keep_monthly: int = 3
    protect_last_verified: bool = True
    protect_parent_chains: bool = True
    legal_hold_enabled: bool = False


class DisasterRecoveryPlan(BaseModel):
    plan_id: str
    application_reference: str
    backup_reference: str
    recovery_point: str
    recovery_priority: str = "HIGH"
    dependency_order: list[str] = Field(default_factory=list)
    expected_recovery_time_s: float = 5.0
    recovery_point_objective_s: float = 3600.0
    recovery_time_objective_s: float = 60.0
    restore_destination: str
    required_approval: bool = True
    verification_strategy: str = "CHECKSUM_AND_INDEPENDENT_FIXTURE_CHECK"
    rollback_strategy: str = "REMOVE_TEMP_DEST_OR_RESTORE_PRE_SNAPSHOT"
    evidence_references: list[str] = Field(default_factory=list)
    expiration: float = Field(default_factory=lambda: time.time() + 900.0)
    plan_hash: str = ""
    schema_version: str = SCHEMA_VERSION
