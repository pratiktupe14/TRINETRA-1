"""Typed models & enums for TRINETRA v3.0 Phase 9.4 Endpoint Intelligence."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class AuthorizationState(str, Enum):
    DRAFT = "DRAFT"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    STOPPED = "STOPPED"


ALLOWED_AUTH_TRANSITIONS: dict[AuthorizationState, set[AuthorizationState]] = {
    AuthorizationState.DRAFT: {AuthorizationState.PENDING, AuthorizationState.REVOKED},
    AuthorizationState.PENDING: {AuthorizationState.APPROVED, AuthorizationState.REVOKED},
    AuthorizationState.APPROVED: {AuthorizationState.ACTIVE, AuthorizationState.REVOKED, AuthorizationState.EXPIRED},
    AuthorizationState.ACTIVE: {AuthorizationState.PAUSED, AuthorizationState.STOPPED, AuthorizationState.REVOKED, AuthorizationState.EXPIRED},
    AuthorizationState.PAUSED: {AuthorizationState.ACTIVE, AuthorizationState.STOPPED, AuthorizationState.REVOKED, AuthorizationState.EXPIRED},
    AuthorizationState.STOPPED: {AuthorizationState.APPROVED, AuthorizationState.REVOKED},
    AuthorizationState.EXPIRED: {AuthorizationState.REVOKED},
    AuthorizationState.REVOKED: set(),
}


class CollectorStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNSUPPORTED = "UNSUPPORTED"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"
    STALE = "STALE"
    RESOURCE_BLOCKED = "RESOURCE_BLOCKED"
    COLLECTION_DISABLED = "COLLECTION_DISABLED"


class AppHealthState(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"
    UNRESPONSIVE = "UNRESPONSIVE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    NOT_MONITORED = "NOT_MONITORED"


class PostureState(str, Enum):
    HEALTHY = "HEALTHY"
    ATTENTION_REQUIRED = "ATTENTION_REQUIRED"
    CONFIGURATION_REVIEW_REQUIRED = "CONFIGURATION_REVIEW_REQUIRED"
    STALE = "STALE"
    UNKNOWN = "UNKNOWN"
    UNSUPPORTED = "UNSUPPORTED"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"


class AnomalyCategory(str, Enum):
    NORMAL = "NORMAL"
    WARMING_UP = "WARMING_UP"
    UNUSUAL = "UNUSUAL"
    SUSTAINED_DEVIATION = "SUSTAINED_DEVIATION"
    HEALTH_DEGRADATION = "HEALTH_DEGRADATION"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


ALL_COLLECTOR_CATEGORIES: tuple[str, ...] = (
    "device_inventory",
    "resource_monitor",
    "process_monitor",
    "service_monitor",
    "application_health",
    "software_inventory",
    "windows_events",
    "linux_events",
    "file_integrity",
    "security_posture",
)

DEFAULT_INTERVALS_S: dict[str, int] = {
    "resource_monitor": 10,
    "process_monitor": 20,
    "service_monitor": 45,
    "application_health": 30,
    "security_posture": 120,
    "file_integrity": 60,
    "software_inventory": 3600,
    "windows_events": 60,
    "linux_events": 60,
    "device_inventory": 3600,
}


class NormalizedEndpointEvent(BaseModel):
    schema_version: str = "endpoint-event-v3.0"
    event_id: str
    endpoint_ref: str
    event_source: str
    event_category: str
    source_record_id: str = ""
    event_timestamp: str
    collection_timestamp: str
    processing_timestamp: str
    process_ref: str = ""
    service_ref: str = ""
    application_ref: str = ""
    file_integrity_ref: str = ""
    resource_measurements: dict[str, Any] = Field(default_factory=dict)
    security_posture_ref: str = ""
    source_confidence: str = "HIGH"
    missing_fields: list[str] = Field(default_factory=list)
    authorization_id: str = ""
    redaction_applied: bool = True
    payload: dict[str, Any] = Field(default_factory=dict)


class WorldModelEndpointContext(BaseModel):
    """Advisory read-only future World Model interface. Zero concat into 280-D/31-D/65-D models."""

    schema_version: str = "wm-endpoint-context-v1.0-advisory"
    endpoint_ref: str
    resource_state: dict[str, Any] = Field(default_factory=dict)
    service_health_state: dict[str, Any] = Field(default_factory=dict)
    application_availability_state: dict[str, Any] = Field(default_factory=dict)
    file_integrity_state: dict[str, Any] = Field(default_factory=dict)
    security_posture_state: dict[str, Any] = Field(default_factory=dict)
    detection_summary: dict[str, Any] = Field(default_factory=dict)
    evidence_confidence: str = "MEDIUM"
    missing_field_mask: list[str] = Field(default_factory=list)
    legacy_280d_altered: bool = False
    legacy_31d_65d_altered: bool = False
    causal_intervention_claim: bool = False
    training_performed: bool = False
