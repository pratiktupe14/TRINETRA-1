"""Typed Pydantic v2 contracts for Phase 9.16 Identity Governance & Zero Trust."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from pydantic import BaseModel, Field

from .config import (
    CertificationDecision,
    IdentityProviderState,
    IdentityType,
    LifecycleState,
    MfaComplianceState,
    SCHEMA_VERSION,
)


def canonical_hash(
    payload: dict[str, Any],
    exclude: tuple[str, ...] = ("plan_hash", "state", "approval_state", "approved_by", "guardian_decision"),
) -> str:
    clean = {k: v for k, v in payload.items() if k not in exclude}
    return hashlib.sha256(json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


class IdentityProviderContract(BaseModel):
    provider_id: str
    name: str
    connector_status: IdentityProviderState
    configuration_state: IdentityProviderState
    authorization_state: IdentityProviderState
    live_connection_enabled: bool = False
    imported_evidence_count: int = 0
    reason: str = ""
    schema_version: str = SCHEMA_VERSION


class IdentityRecord(BaseModel):
    identity_ref: str
    tenant_namespace: str
    identity_type: IdentityType = IdentityType.UNKNOWN
    lifecycle_state: LifecycleState = LifecycleState.UNKNOWN
    department: str = "UNKNOWN"
    owner_ref: str = "UNASSIGNED"
    mfa_state: MfaComplianceState = MfaComplianceState.UNKNOWN
    mfa_enforced: bool = False
    is_privileged: bool = False
    is_emergency_break_glass: bool = False
    last_activity_days_ago: int | None = None
    review_due: bool = False
    credentials_stored: bool = False
    schema_version: str = SCHEMA_VERSION


class CertificationCampaign(BaseModel):
    campaign_id: str
    tenant_namespace: str
    title: str
    reviewer_ref: str
    target_identity_ref: str
    decision: CertificationDecision = CertificationDecision.PENDING
    rationale: str = ""
    deadline_ts: float = Field(default_factory=lambda: time.time() + 86400.0)
    account_mutation_triggered: bool = False
    history: list[dict[str, Any]] = Field(default_factory=list)


class IdentityResponsePlan(BaseModel):
    plan_id: str
    tenant_namespace: str
    target_identity_ref: str
    proposal_type: str
    evidence_refs: list[str] = Field(default_factory=list)
    account_mutation_requested: bool = False
    target_namespace_kind: str = "DISPOSABLE_FIXTURE"  # DISPOSABLE_FIXTURE | LIVE_DIRECTORY
    state: str = "AWAITING_APPROVAL"
    approval_state: str = "PENDING"
    guardian_decision: str = "PENDING"
    approved_by: str | None = None
    created_at: float = Field(default_factory=time.time)
    expires_at: float = Field(default_factory=lambda: time.time() + 900.0)
    plan_hash: str = ""
    schema_version: str = SCHEMA_VERSION
