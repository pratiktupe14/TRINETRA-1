"""Typed Contracts for TRINETRA v2.0 Phase 7.6 Managed Endpoint Isolation & Containment."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DeviceEnrollmentClass(str, Enum):
    OBSERVED_DEVICE = "OBSERVED_DEVICE"
    AUTHORIZED_MONITORED_DEVICE = "AUTHORIZED_MONITORED_DEVICE"
    REGISTERED_MANAGED_DEVICE = "REGISTERED_MANAGED_DEVICE"
    ISOLATED_LAB_DEVICE = "ISOLATED_LAB_DEVICE"
    UNVERIFIED_DEVICE = "UNVERIFIED_DEVICE"


class ProviderCapabilityState(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    UNSUPPORTED = "UNSUPPORTED"
    UNCONFIGURED = "UNCONFIGURED"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"
    LICENSE_REQUIRED = "LICENSE_REQUIRED"
    LAB_ONLY = "LAB_ONLY"


class DeviceTrustPosture(str, Enum):
    TRUSTED_BASELINE = "TRUSTED_BASELINE"
    DEGRADED_POSTURE = "DEGRADED_POSTURE"
    SUSPICIOUS_ACTIVITY = "SUSPICIOUS_ACTIVITY"
    SUPPORTED_COMPROMISE_EVIDENCE = "SUPPORTED_COMPROMISE_EVIDENCE"
    PROVIDER_CONFIRMED_THREAT = "PROVIDER_CONFIRMED_THREAT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    UNKNOWN = "UNKNOWN"


class RelationshipClass(str, Enum):
    OBSERVED_COMMUNICATION = "OBSERVED_COMMUNICATION"
    BASELINE_DEVIATION = "BASELINE_DEVIATION"
    SUSPECTED_LATERAL_MOVEMENT = "SUSPECTED_LATERAL_MOVEMENT"
    SUPPORTED_SECURITY_FINDING = "SUPPORTED_SECURITY_FINDING"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ContainmentCategory(str, Enum):
    MONITOR_ONLY = "MONITOR_ONLY"
    INVESTIGATE_DEVICE = "INVESTIGATE_DEVICE"
    APPLICATION_LEVEL_LAB_CONTAINMENT = "APPLICATION_LEVEL_LAB_CONTAINMENT"
    MANAGED_ENDPOINT_ISOLATION_PROPOSAL = "MANAGED_ENDPOINT_ISOLATION_PROPOSAL"
    AUTHORIZED_NETWORK_SEGMENTATION_PROPOSAL = "AUTHORIZED_NETWORK_SEGMENTATION_PROPOSAL"
    RECOVERY_ASSESSMENT = "RECOVERY_ASSESSMENT"
    MANAGED_ENDPOINT_REINTEGRATION_PROPOSAL = "MANAGED_ENDPOINT_REINTEGRATION_PROPOSAL"
    HUMAN_ESCALATION = "HUMAN_ESCALATION"


class ContainmentLifecycleState(str, Enum):
    REGISTERED = "REGISTERED"
    SUSPECTED = "SUSPECTED"
    INVESTIGATION_PENDING = "INVESTIGATION_PENDING"
    CONTAINMENT_PROPOSED = "CONTAINMENT_PROPOSED"
    GUARDIAN_REVIEW = "GUARDIAN_REVIEW"
    APPROVAL_PENDING = "APPROVAL_PENDING"
    APPROVED = "APPROVED"
    CONTAINMENT_REQUESTED = "CONTAINMENT_REQUESTED"
    VERIFICATION_PENDING = "VERIFICATION_PENDING"
    CONTAINED = "CONTAINED"
    CONTAINMENT_FAILED = "CONTAINMENT_FAILED"
    RECOVERY_ASSESSMENT = "RECOVERY_ASSESSMENT"
    REINTEGRATION_PROPOSED = "REINTEGRATION_PROPOSED"
    REINTEGRATION_APPROVED = "REINTEGRATION_APPROVED"
    REINTEGRATION_REQUESTED = "REINTEGRATION_REQUESTED"
    REINTEGRATED = "REINTEGRATED"
    ESCALATED = "ESCALATED"


class ContainmentVerificationStatus(str, Enum):
    VERIFIED_CONTAINED = "VERIFIED_CONTAINED"
    PARTIALLY_CONTAINED = "PARTIALLY_CONTAINED"
    CONTAINMENT_FAILED = "CONTAINMENT_FAILED"
    MANAGEMENT_ACCESS_DEGRADED = "MANAGEMENT_ACCESS_DEGRADED"
    VERIFICATION_PENDING = "VERIFICATION_PENDING"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    UNSUPPORTED = "UNSUPPORTED"


class RecoveryEligibility(str, Enum):
    RECOVERY_NOT_STARTED = "RECOVERY_NOT_STARTED"
    RECOVERY_IN_PROGRESS = "RECOVERY_IN_PROGRESS"
    RECOVERY_VERIFICATION_PENDING = "RECOVERY_VERIFICATION_PENDING"
    READY_FOR_REINTEGRATION_REVIEW = "READY_FOR_REINTEGRATION_REVIEW"
    NOT_READY = "NOT_READY"
    MANUAL_REVIEW_REQUIRED = "MANUAL_REVIEW_REQUIRED"


class ManagedEndpoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    managed_endpoint_id: str = Field(default_factory=lambda: f"MEP-{uuid.uuid4().hex[:8].upper()}")
    device_inventory_ref: str = ""
    display_name: str = Field(..., min_length=1, max_length=128)
    os_family: str = "UNKNOWN"
    management_provider: str = "trinetra_simulation_adapter"
    provider_device_id: str = ""
    enrollment_class: DeviceEnrollmentClass = DeviceEnrollmentClass.OBSERVED_DEVICE
    owner_authorized: bool = False
    is_trinetra_host: bool = False
    monitoring_scope: str = "PASSIVE_READ_ONLY"
    containment_scope: str = "NONE"
    device_role: str = "STANDARD_ENDPOINT"
    verified_ts: float | None = None
    last_heartbeat_ts: float | None = None
    containment_state: ContainmentLifecycleState = ContainmentLifecycleState.REGISTERED


class TrustAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assessment_id: str = Field(default_factory=lambda: f"TRUST-{uuid.uuid4().hex[:8].upper()}")
    managed_endpoint_id: str
    posture: DeviceTrustPosture = DeviceTrustPosture.INSUFFICIENT_EVIDENCE
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    evidence_refs: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    explanation: str = ""
    recommended_investigation: str = "Continue passive monitoring."
    assessed_ts: float = Field(default_factory=time.time)


class ContainmentProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str = Field(default_factory=lambda: f"CONT-{uuid.uuid4().hex[:8].upper()}")
    incident_id: str
    managed_endpoint_id: str
    verified_target_identity: str
    category: ContainmentCategory
    containment_scope: str = "FIXTURE_PEER_ONLY"
    provider_id: str = "trinetra_simulation_adapter"
    execution_environment: Literal["READ_ONLY", "SIMULATION", "CONTROLLED_APPLICATION_FIXTURE", "AUTHORIZED_ISOLATED_LAB", "PHYSICAL_HOST"] = "SIMULATION"
    supporting_evidence_refs: list[str] = Field(default_factory=list)
    expected_benefit: str = "Contain suspected peer communication."
    expected_service_impact: Literal["NONE", "LOW", "MEDIUM", "HIGH", "CRITICAL"] = "LOW"
    management_connectivity_preserved: bool = True
    recovery_access_available: bool = True
    max_duration_sec: int = Field(default=900, ge=1, le=86400)
    approval_ref: str | None = None
    verification_conditions: dict[str, Any] = Field(default_factory=dict)
    reintegration_plan: dict[str, Any] = Field(default_factory=dict)
    expires_at: float = Field(default_factory=lambda: time.time() + 900.0)
    idempotency_key: str = Field(default_factory=lambda: f"CONTIDEM-{uuid.uuid4().hex[:12].upper()}")
    plan_hash: str = ""
    command_override: str | None = None
    is_experimental_model_only: bool = False
    ood_only: bool = False

    @model_validator(mode="after")
    def _populate_hash(self) -> "ContainmentProposal":
        if not self.plan_hash:
            self.plan_hash = compute_containment_plan_hash(self)
        return self

    def core_dict(self) -> dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "incident_id": self.incident_id,
            "managed_endpoint_id": self.managed_endpoint_id,
            "verified_target_identity": self.verified_target_identity,
            "category": self.category.value,
            "containment_scope": self.containment_scope,
            "execution_environment": self.execution_environment,
            "max_duration_sec": self.max_duration_sec,
            "idempotency_key": self.idempotency_key,
            "expires_at": round(float(self.expires_at), 3),
            "command_override": self.command_override,
        }


class RecoveryAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assessment_id: str = Field(default_factory=lambda: f"RECA-{uuid.uuid4().hex[:8].upper()}")
    managed_endpoint_id: str
    containment_proposal_id: str
    eligibility: RecoveryEligibility = RecoveryEligibility.RECOVERY_NOT_STARTED
    verified_findings: list[str] = Field(default_factory=list)
    unresolved_findings: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    recommended_next_actions: list[str] = Field(default_factory=list)
    assessed_ts: float = Field(default_factory=time.time)


def compute_containment_plan_hash(prop: ContainmentProposal | dict[str, Any]) -> str:
    payload = prop.core_dict() if isinstance(prop, ContainmentProposal) else prop
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def export_managed_endpoint_schema(output_path: Path | None = None) -> dict[str, Any]:
    schema = ManagedEndpoint.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "TRINETRA v2.0 Managed Endpoint Schema"
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return schema
