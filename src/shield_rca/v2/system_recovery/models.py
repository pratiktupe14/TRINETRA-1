"""Typed Contracts for TRINETRA v2.0 Phase 7.5 OS Intelligence & System Recovery."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CapabilityState(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    UNSUPPORTED = "UNSUPPORTED"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"
    RESOURCE_BLOCKED = "RESOURCE_BLOCKED"
    UNKNOWN = "UNKNOWN"


class AppHealthState(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILED = "FAILED"
    UNRESPONSIVE = "UNRESPONSIVE"
    DEPENDENCY_FAILURE = "DEPENDENCY_FAILURE"
    CONFIGURATION_FAILURE = "CONFIGURATION_FAILURE"
    UNKNOWN = "UNKNOWN"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ServiceFailureClass(str, Enum):
    OBSERVED_SERVICE_FAILURE = "OBSERVED_SERVICE_FAILURE"
    SUSPECTED_DEPENDENCY_ISSUE = "SUSPECTED_DEPENDENCY_ISSUE"
    CONFIGURATION_MISMATCH = "CONFIGURATION_MISMATCH"
    RESOURCE_RELATED_FAILURE = "RESOURCE_RELATED_FAILURE"
    CONFIRMED_ROOT_CAUSE = "CONFIRMED_ROOT_CAUSE"
    UNKNOWN_CAUSE = "UNKNOWN_CAUSE"


class VerificationStatus(str, Enum):
    VERIFIED_RECOVERED = "VERIFIED_RECOVERED"
    PARTIALLY_RECOVERED = "PARTIALLY_RECOVERED"
    FAILED_VERIFICATION = "FAILED_VERIFICATION"
    RECURRING_FAILURE = "RECURRING_FAILURE"
    ROLLBACK_REQUIRED = "ROLLBACK_REQUIRED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    MANUAL_RECOVERY_REQUIRED = "MANUAL_RECOVERY_REQUIRED"


class RecoveryCategory(str, Enum):
    APPLICATION_RESTART = "APPLICATION_RESTART"
    TEST_SERVICE_RECOVERY = "TEST_SERVICE_RECOVERY"
    APPLICATION_CONFIGURATION_RESTORE = "APPLICATION_CONFIGURATION_RESTORE"
    APPLICATION_FILE_RESTORE = "APPLICATION_FILE_RESTORE"
    DEPENDENCY_RECOVERY_PROPOSAL = "DEPENDENCY_RECOVERY_PROPOSAL"
    SYSTEM_INTEGRITY_DIAGNOSTIC = "SYSTEM_INTEGRITY_DIAGNOSTIC"
    OS_REPAIR_PROPOSAL = "OS_REPAIR_PROPOSAL"
    UPDATE_RECOVERY_PROPOSAL = "UPDATE_RECOVERY_PROPOSAL"
    RESOURCE_RECOVERY_RECOMMENDATION = "RESOURCE_RECOVERY_RECOMMENDATION"
    RECOVERY_ESCALATION = "RECOVERY_ESCALATION"


PROTECTED_WINDOWS_SERVICES = frozenset({
    "windefend",
    "mpssvc",
    "sense",
    "wscsvc",
    "eventlog",
    "rpcss",
    "winmgmt",
    "securityhealthservice",
    "wdnisdrv",
    "bfe",
})


class SystemHealthObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observation_id: str = Field(default_factory=lambda: f"OSOBS-{uuid.uuid4().hex[:8].upper()}")
    endpoint_id: str = "LOCAL_HOST"
    collection_ts: float = Field(default_factory=time.time)
    evidence_source: str = "trinetra_endpoint_collectors"
    severity: Literal["INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"] = "INFO"
    availability: CapabilityState = CapabilityState.AVAILABLE
    freshness_sec: float = 0.0
    permission_status: str = "GRANTED"
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    os_name: str = "UNKNOWN"
    os_version: str = "UNKNOWN"
    os_build: str = "UNKNOWN"
    uptime_seconds: float | None = None
    cpu_percent: float | None = None
    ram_percent: float | None = None
    ram_available_gb: float | None = None
    ram_total_gb: float | None = None
    swap_percent: float | None = None
    disks: list[dict[str, Any]] = Field(default_factory=list)
    services_total: int = 0
    services_running: int = 0
    services_stopped_auto: list[str] = Field(default_factory=list)
    recent_event_errors_count: int = 0
    windows_update_status: str = "UNKNOWN"
    pending_restart: bool | None = None
    integrity_status: str = "NOT_SCANNED_READ_ONLY"
    overall_health: str = "HEALTHY"
    missing_fields: list[str] = Field(default_factory=list)


class DiagnosticProviderRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_id: str
    provider_name: str
    category: str
    capability_state: CapabilityState
    read_only_supported: bool = True
    repair_enabled_on_host: bool = False
    requires_admin_for_repair: bool = True
    executable_found: bool = False
    notes: str = ""
    checked_ts: float = Field(default_factory=time.time)


class AuthorizedApplication(BaseModel):
    model_config = ConfigDict(extra="forbid")

    app_id: str = Field(default_factory=lambda: f"APP-{uuid.uuid4().hex[:8].upper()}")
    app_name: str = Field(..., min_length=1, max_length=128)
    version: str = "1.0.0"
    endpoint_id: str = "LOCAL_HOST"
    working_dir: str = Field(..., min_length=2, max_length=512)
    executable_ref: str = ""
    health_url: str = ""
    expected_state: Literal["RUNNING", "STOPPED"] = "RUNNING"
    supported_recovery: list[RecoveryCategory] = Field(default_factory=list)
    critical_dependencies: list[str] = Field(default_factory=list)
    approved_config_file: str = ""
    trusted_manifest_hash: str = ""
    ownership_token: str = ""
    is_owned_fixture: bool = False
    authorized_for_recovery: bool = False
    last_health_state: AppHealthState = AppHealthState.UNKNOWN
    registered_ts: float = Field(default_factory=time.time)
    last_observed_ts: float | None = None


class RootCauseRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diagnosis_id: str = Field(default_factory=lambda: f"RCA-{uuid.uuid4().hex[:8].upper()}")
    incident_id: str
    endpoint_id: str = "LOCAL_HOST"
    target_id: str
    observed_symptoms: list[str] = Field(default_factory=list)
    supporting_evidence: list[str] = Field(default_factory=list)
    alternative_hypotheses: list[str] = Field(default_factory=list)
    most_plausible_cause: str
    is_verified_root_cause: bool = False
    evidence_confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    missing_evidence: list[str] = Field(default_factory=list)
    recommended_diagnostics: list[str] = Field(default_factory=list)
    proposed_recovery_categories: list[RecoveryCategory] = Field(default_factory=list)
    provider: str = "deterministic_local_rca"
    created_ts: float = Field(default_factory=time.time)


class RecoveryProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_id: str = Field(default_factory=lambda: f"RECACT-{uuid.uuid4().hex[:8].upper()}")
    incident_id: str
    endpoint_id: str = "LOCAL_HOST"
    target_identity: str
    evidence_refs: list[str] = Field(default_factory=list)
    category: RecoveryCategory
    expected_outcome: str
    required_permissions: list[str] = Field(default_factory=list)
    impact_assessment: Literal["NONE", "LOW", "MEDIUM", "HIGH", "CRITICAL"] = "LOW"
    risk_classification: Literal["MINIMAL", "LOW", "MEDIUM", "HIGH", "CRITICAL"] = "LOW"
    approval_ref: str | None = None
    plan_hash: str = ""
    expires_at: float = Field(default_factory=lambda: time.time() + 900.0)
    resource_requirements: dict[str, Any] = Field(default_factory=dict)
    verification_criteria: dict[str, Any] = Field(default_factory=dict)
    rollback_plan: dict[str, Any] = Field(default_factory=dict)
    execution_environment: Literal["READ_ONLY", "SIMULATION", "OWNED_FIXTURE", "ISOLATED_GUEST", "HOST_DISABLED"] = "SIMULATION"
    idempotency_key: str = Field(default_factory=lambda: f"RECIDEM-{uuid.uuid4().hex[:12].upper()}")
    command_override: str | None = None  # Must ALWAYS remain None (no arbitrary commands)
    trusted_source: bool = True
    backup_verified: bool = True
    is_experimental_model_only: bool = False

    @model_validator(mode="after")
    def _compute_hash(self) -> "RecoveryProposal":
        if not self.plan_hash:
            self.plan_hash = compute_recovery_plan_hash(self)
        return self

    def core_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "incident_id": self.incident_id,
            "endpoint_id": self.endpoint_id,
            "target_identity": self.target_identity,
            "category": self.category.value,
            "execution_environment": self.execution_environment,
            "expected_outcome": self.expected_outcome,
            "idempotency_key": self.idempotency_key,
            "expires_at": round(float(self.expires_at), 3),
            "command_override": self.command_override,
        }


def compute_recovery_plan_hash(prop: RecoveryProposal | dict[str, Any]) -> str:
    payload = prop.core_dict() if isinstance(prop, RecoveryProposal) else prop
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def export_system_health_schema(output_path: Path | None = None) -> dict[str, Any]:
    schema = SystemHealthObservation.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "TRINETRA v2.0 System Health Observation Schema"
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return schema
