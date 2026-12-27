"""Typed Contracts for TRINETRA v2.0 Phase 7.7 Backup, Ransomware Intel & Data Recovery."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BackupProviderState(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    UNCONFIGURED = "UNCONFIGURED"
    UNSUPPORTED = "UNSUPPORTED"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"
    RESOURCE_BLOCKED = "RESOURCE_BLOCKED"


class RansomwarePosture(str, Enum):
    NORMAL_ACTIVITY = "NORMAL_ACTIVITY"
    BASELINE_DEVIATION = "BASELINE_DEVIATION"
    SUSPICIOUS_FILE_ACTIVITY = "SUSPICIOUS_FILE_ACTIVITY"
    SUSPECTED_RANSOMWARE_BEHAVIOUR = "SUSPECTED_RANSOMWARE_BEHAVIOUR"
    PROVIDER_CONFIRMED_THREAT = "PROVIDER_CONFIRMED_THREAT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class RecoveryPointStatus(str, Enum):
    VERIFIED_INTEGRITY = "VERIFIED_INTEGRITY"
    UNVERIFIED = "UNVERIFIED"
    CORRUPTED = "CORRUPTED"
    POSSIBLY_CONTAMINATED = "POSSIBLY_CONTAMINATED"
    UNAVAILABLE = "UNAVAILABLE"
    RECOVERY_CANDIDATE = "RECOVERY_CANDIDATE"


class DataVerificationStatus(str, Enum):
    VERIFIED_RECOVERED = "VERIFIED_RECOVERED"
    PARTIALLY_RECOVERED = "PARTIALLY_RECOVERED"
    INTEGRITY_MISMATCH = "INTEGRITY_MISMATCH"
    RECOVERY_FAILED = "RECOVERY_FAILED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    MANUAL_REVIEW_REQUIRED = "MANUAL_REVIEW_REQUIRED"


class ProtectionScope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope_id: str = Field(default_factory=lambda: f"SCOPE-{uuid.uuid4().hex[:8].upper()}")
    display_name: str = Field(..., min_length=1, max_length=128)
    authorized_dir: str = Field(..., min_length=2, max_length=512)
    endpoint_id: str = "LOCAL_HOST"
    owner_authorized: bool = False
    is_owned_fixture: bool = False
    included_extensions: list[str] = Field(default_factory=lambda: [".txt", ".json", ".yaml", ".yml", ".csv", ".md", ".ini", ".toml"])
    max_storage_mb: int = Field(default=64, ge=1, le=2048)
    rpo_target_sec: int = Field(default=3600, ge=60)
    rto_target_sec: int = Field(default=300, ge=10)
    retention_versions: int = Field(default=5, ge=1, le=100)
    auto_delete_enabled: bool = False
    registered_ts: float = Field(default_factory=time.time)
    last_backup_id: str | None = None
    last_verified_recovery_point_id: str | None = None


class BackupManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    backup_id: str = Field(default_factory=lambda: f"BKP-{uuid.uuid4().hex[:8].upper()}")
    scope_id: str
    version_number: int = Field(default=1, ge=1)
    backup_dir: str
    created_ts: float = Field(default_factory=time.time)
    file_count: int = 0
    total_bytes: int = 0
    files: dict[str, dict[str, Any]] = Field(default_factory=dict)  # rel -> {sha256, size_bytes}
    manifest_sha256: str = ""
    completion_status: Literal["COMPLETE", "INCOMPLETE", "FAILED"] = "COMPLETE"
    integrity_status: RecoveryPointStatus = RecoveryPointStatus.VERIFIED_INTEGRITY
    duration_ms: float = 0.0
    label: str = "ACTUAL_AUTHORIZED_FIXTURE_BACKUP"


class RecoveryPointRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recovery_point_id: str = Field(default_factory=lambda: f"RP-{uuid.uuid4().hex[:8].upper()}")
    backup_id: str
    scope_id: str
    version_number: int = 1
    created_ts: float = Field(default_factory=time.time)
    last_verified_ts: float | None = None
    file_count: int = 0
    total_bytes: int = 0
    status: RecoveryPointStatus = RecoveryPointStatus.VERIFIED_INTEGRITY
    notes: str = "Hash-verified content does not prove malware-free creation."


class RansomwareAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assessment_id: str = Field(default_factory=lambda: f"RANS-{uuid.uuid4().hex[:8].upper()}")
    endpoint_id: str = "LOCAL_HOST"
    scope_id: str
    posture: RansomwarePosture = RansomwarePosture.INSUFFICIENT_EVIDENCE
    confidence: float = Field(default=0.4, ge=0.0, le=1.0)
    evidence_refs: list[str] = Field(default_factory=list)
    observed_modifications: int = 0
    observed_renames: int = 0
    observed_deletions: int = 0
    alternative_explanations: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    recommended_action: str = "Continue passive observation and preserve verified recovery points."
    evidence_label: str = "SIMULATED_RANSOMWARE_EVIDENCE"
    assessed_ts: float = Field(default_factory=time.time)


class DataRecoveryPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_id: str = Field(default_factory=lambda: f"DREC-{uuid.uuid4().hex[:8].upper()}")
    incident_id: str
    scope_id: str
    recovery_point_id: str
    backup_id: str
    restore_destination: str
    affected_files: list[str] = Field(default_factory=list)
    conflict_strategy: Literal["SEPARATE_DIR_NO_OVERWRITE", "OVERWRITE_EXPLICIT_AUTH"] = "SEPARATE_DIR_NO_OVERWRITE"
    approval_ref: str | None = None
    expires_at: float = Field(default_factory=lambda: time.time() + 900.0)
    idempotency_key: str = Field(default_factory=lambda: f"DRECIDEM-{uuid.uuid4().hex[:12].upper()}")
    plan_hash: str = ""
    execution_environment: Literal["SIMULATION", "OWNED_FIXTURE", "HOST_DISABLED"] = "OWNED_FIXTURE"
    delete_backups_requested: bool = False
    is_experimental_model_only: bool = False

    @model_validator(mode="after")
    def _populate_hash(self) -> "DataRecoveryPlan":
        if not self.plan_hash:
            self.plan_hash = compute_data_recovery_plan_hash(self)
        return self

    def core_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "incident_id": self.incident_id,
            "scope_id": self.scope_id,
            "recovery_point_id": self.recovery_point_id,
            "backup_id": self.backup_id,
            "restore_destination": self.restore_destination,
            "conflict_strategy": self.conflict_strategy,
            "idempotency_key": self.idempotency_key,
            "expires_at": round(float(self.expires_at), 3),
            "delete_backups_requested": self.delete_backups_requested,
        }


def compute_data_recovery_plan_hash(plan: DataRecoveryPlan | dict[str, Any]) -> str:
    payload = plan.core_dict() if isinstance(plan, DataRecoveryPlan) else plan
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def export_protected_data_schema(output_path: Path | None = None) -> dict[str, Any]:
    schema = ProtectionScope.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "TRINETRA v2.0 Protected Data Scope Schema"
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return schema
