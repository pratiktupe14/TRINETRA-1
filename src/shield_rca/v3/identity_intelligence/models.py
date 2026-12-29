"""Typed versioned contracts & enums for TRINETRA v3.0 Phase 9.6 Identity Intelligence."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class IdentityClass(str, Enum):
    HUMAN_USER = "HUMAN_USER"
    SERVICE_ACCOUNT = "SERVICE_ACCOUNT"
    MACHINE_ACCOUNT = "MACHINE_ACCOUNT"
    SYSTEM_ACCOUNT = "SYSTEM_ACCOUNT"
    MANAGED_IDENTITY = "MANAGED_IDENTITY"
    OBSERVED_IDENTITY = "OBSERVED_IDENTITY"
    SYNTHETIC_IDENTITY = "SYNTHETIC_IDENTITY"
    UNKNOWN = "UNKNOWN"


class AuthOutcome(str, Enum):
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    PARTIAL = "PARTIAL"
    UNKNOWN = "UNKNOWN"
    UNSUPPORTED = "UNSUPPORTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class AccountHealthState(str, Enum):
    VERIFIED = "VERIFIED"
    OBSERVED = "OBSERVED"
    INFERRED = "INFERRED"
    UNKNOWN = "UNKNOWN"
    UNAVAILABLE = "UNAVAILABLE"
    STALE = "STALE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class MfaPostureState(str, Enum):
    VERIFIED_ENABLED = "VERIFIED_ENABLED"
    VERIFIED_DISABLED = "VERIFIED_DISABLED"
    POLICY_REQUIRED = "POLICY_REQUIRED"
    EXEMPT = "EXEMPT"
    UNKNOWN = "UNKNOWN"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class DirectoryCapability(str, Enum):
    UNCONFIGURED = "UNCONFIGURED"
    EXPORT_ONLY = "EXPORT_ONLY"
    AUTHORIZATION_REQUIRED = "AUTHORIZATION_REQUIRED"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"
    UNSUPPORTED_PLATFORM = "UNSUPPORTED_PLATFORM"
    AVAILABLE = "AVAILABLE"
    ERROR = "ERROR"


class RiskLevel(str, Enum):
    INFORMATIONAL = "INFORMATIONAL"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class AuthState(str, Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    EMERGENCY_STOPPED = "EMERGENCY_STOPPED"


ALLOWED_ID_AUTH_TRANSITIONS: dict[AuthState, set[AuthState]] = {
    AuthState.DRAFT: {AuthState.ACTIVE, AuthState.REVOKED},
    AuthState.ACTIVE: {AuthState.PAUSED, AuthState.STOPPED, AuthState.EXPIRED, AuthState.REVOKED, AuthState.EMERGENCY_STOPPED},
    AuthState.PAUSED: {AuthState.ACTIVE, AuthState.STOPPED, AuthState.EXPIRED, AuthState.REVOKED, AuthState.EMERGENCY_STOPPED},
    AuthState.STOPPED: {AuthState.ACTIVE, AuthState.REVOKED},
    AuthState.EXPIRED: {AuthState.REVOKED},
    AuthState.REVOKED: set(),
    AuthState.EMERGENCY_STOPPED: {AuthState.REVOKED},
}


class AuthEventRecord(BaseModel):
    schema_version: str = "identity-auth-event-v3.0"
    event_id: str
    source_namespace: str
    source_version: str = "v1"
    event_timestamp: float | None = None
    event_timestamp_iso: str | None = None
    relative_timestamp_s: float | None = None
    ingestion_timestamp: str
    identity_id: str
    src_device_id: str | None = None
    dst_device_id: str | None = None
    auth_category: str = "UNKNOWN"
    logon_category: str = "UNKNOWN"
    outcome: str = AuthOutcome.UNKNOWN.value
    event_category: str = "AUTHENTICATION"
    session_ref: str | None = None
    provenance: str = ""
    authorization_ref: str = ""
    data_quality: str = "OBSERVED"
    missing_fields: list[str] = Field(default_factory=list)
    privacy_class: str = "PSEUDONYMOUS_METADATA_ONLY"


class IdentityTwinState(BaseModel):
    schema_version: str = "identity-twin-v3.0"
    snapshot_id: str
    created_at: str
    source_namespace: str
    state_origin: str = "OBSERVED_OFFLINE"  # OBSERVED_OFFLINE | SIMULATED | MIXED
    observed_values: dict[str, Any] = Field(default_factory=dict)
    estimated_values: dict[str, Any] = Field(default_factory=dict)
    simulated_values: dict[str, Any] = Field(default_factory=dict)
    predicted_values: dict[str, Any] = Field(default_factory=dict)
    missing_feature_mask: list[str] = Field(default_factory=list)
    account_health_summary: dict[str, Any] = Field(default_factory=dict)
    policy_compliance_summary: dict[str, Any] = Field(default_factory=dict)
    baseline_state: dict[str, Any] = Field(default_factory=dict)
    risk_summary: dict[str, Any] = Field(default_factory=dict)
    legacy_network_models_altered: bool = False
    training_performed: bool = False
