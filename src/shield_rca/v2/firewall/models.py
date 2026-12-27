"""Typed Contracts for Phase 7.3 Firewall Management & Network Healing."""

from __future__ import annotations

import json
import time
import uuid
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class FirewallCapabilityState(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    UNSUPPORTED = "UNSUPPORTED"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"
    MANAGED_BY_EXTERNAL_POLICY = "MANAGED_BY_EXTERNAL_POLICY"
    UNKNOWN = "UNKNOWN"


class RuleOwnership(str, Enum):
    SYSTEM_MANAGED = "SYSTEM_MANAGED"
    ORGANIZATION_MANAGED = "ORGANIZATION_MANAGED"
    THIRD_PARTY_MANAGED = "THIRD_PARTY_MANAGED"
    USER_MANAGED = "USER_MANAGED"
    TRINETRA_MANAGED = "TRINETRA_MANAGED"
    UNKNOWN = "UNKNOWN"


class ConnectionRiskLevel(str, Enum):
    NORMAL_OBSERVATION = "NORMAL_OBSERVATION"
    ANOMALOUS_CONNECTION = "ANOMALOUS_CONNECTION"
    SUSPICIOUS_CONNECTION = "SUSPICIOUS_CONNECTION"
    SUPPORTED_THREAT_EVIDENCE = "SUPPORTED_THREAT_EVIDENCE"
    CONFIRMED_PROVIDER_FINDING = "CONFIRMED_PROVIDER_FINDING"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ManagedRuleState(str, Enum):
    PROPOSED = "PROPOSED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    EXECUTING = "EXECUTING"
    ACTIVE = "ACTIVE"
    VERIFICATION_PENDING = "VERIFICATION_PENDING"
    VERIFIED = "VERIFIED"
    EXPIRATION_PENDING = "EXPIRATION_PENDING"
    EXPIRED = "EXPIRED"
    ROLLBACK_PENDING = "ROLLBACK_PENDING"
    ROLLED_BACK = "ROLLED_BACK"
    FAILED = "FAILED"
    ESCALATED = "ESCALATED"


class FirewallVerificationOutcome(str, Enum):
    VERIFIED = "VERIFIED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    CONNECTIVITY_DEGRADED = "CONNECTIVITY_DEGRADED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    UNSUPPORTED = "UNSUPPORTED"


class FirewallProfileRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    enabled: bool | None = None
    default_inbound_action: str = "UNKNOWN"
    default_outbound_action: str = "UNKNOWN"
    collected_at_ts: float = Field(default_factory=time.time)


class FirewallRuleRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_id: str
    display_name: str
    rule_group: str = ""
    enabled: bool = True
    direction: str = "UNKNOWN"
    action: str = "UNKNOWN"
    profiles: str = "Any"
    protocol: str = "Any"
    local_port: str = "Any"
    remote_port: str = "Any"
    local_address: str = "Any"
    remote_address: str = "Any"
    policy_origin: str = "LOCAL_STORE"
    ownership: RuleOwnership = RuleOwnership.UNKNOWN
    permission_status: str = "READ_ONLY"
    collected_at_ts: float = Field(default_factory=time.time)


class FirewallRecommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recommendation_id: str = Field(default_factory=lambda: f"FWREC-{uuid.uuid4().hex[:8].upper()}")
    incident_id: str
    endpoint_id: str
    evidence_refs: list[str] = Field(default_factory=list)
    rule_type: Literal["TEMP_SCOPED_BLOCK", "INBOUND_RESTRICT", "OUTBOUND_RESTRICT", "REMOVE_TRINETRA_RULE", "EXPIRE_TRINETRA_RULE"] = "TEMP_SCOPED_BLOCK"
    target_scope: str
    direction: Literal["INBOUND", "OUTBOUND"] = "OUTBOUND"
    protocol: Literal["TCP", "UDP", "ICMP", "ANY"] = "TCP"
    port_scope: str = "443"
    expected_benefit: str
    expected_impact: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "LOW"
    evidence_confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    duration_seconds: int = Field(default=300, ge=30, le=86400)
    expires_ts: float = Field(default_factory=lambda: time.time() + 300.0)
    execution_environment: Literal["SIMULATION", "ISOLATED_LAB", "PHYSICAL_HOST"] = "SIMULATION"
    created_ts: float = Field(default_factory=time.time)


class ManagedRuleRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    managed_rule_id: str = Field(default_factory=lambda: f"TRN-FW-{uuid.uuid4().hex[:8].upper()}")
    owner_tag: str = Field(default="TRINETRA_MANAGED")
    incident_id: str
    endpoint_id: str
    target_scope: str
    direction: str = "OUTBOUND"
    protocol: str = "TCP"
    port_scope: str = "443"
    state: ManagedRuleState = ManagedRuleState.ACTIVE
    execution_environment: Literal["SIMULATION", "ISOLATED_LAB"] = "SIMULATION"
    approval_ref: str | None = None
    verification_outcome: FirewallVerificationOutcome = FirewallVerificationOutcome.INSUFFICIENT_EVIDENCE
    created_ts: float = Field(default_factory=time.time)
    expires_ts: float = Field(default_factory=lambda: time.time() + 300.0)
    rollback_note: str | None = None


def export_firewall_rule_schema(output_path: Path | None = None) -> dict[str, Any]:
    schema = FirewallRuleRecord.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "TRINETRA v2.0 Firewall Rule Schema"
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return schema
