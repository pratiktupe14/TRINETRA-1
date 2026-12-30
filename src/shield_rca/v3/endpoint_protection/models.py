"""Typed Pydantic v2 contracts for Phase 9.15 Endpoint Protection & Containment."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from pydantic import BaseModel, Field

from .config import ContainmentProposalType, ProviderState, ReputationClass, ReviewState, SCHEMA_VERSION


def canonical_hash(
    payload: dict[str, Any],
    exclude: tuple[str, ...] = ("plan_hash", "state", "approval_state", "approved_by", "guardian_decision"),
) -> str:
    clean = {k: v for k, v in payload.items() if k not in exclude}
    return hashlib.sha256(json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


class SecurityProviderContract(BaseModel):
    provider_id: str
    name: str
    category: str
    availability: ProviderState
    authorization_state: ProviderState
    enabled_state: ProviderState
    platform: str
    host_modification_allowed: bool = False
    reason: str = ""
    schema_version: str = SCHEMA_VERSION


class ContainmentProposal(BaseModel):
    proposal_id: str
    proposal_type: ContainmentProposalType
    incident_ref: str = "inc_fixture_01"
    evidence_refs: list[str] = Field(default_factory=list)
    evidence_class: str = "OBSERVED_FIXTURE"  # OBSERVED_FIXTURE | PREDICTED_ONLY | SIMULATED
    target_namespace: str = "DISPOSABLE_FIXTURE"
    target_fixture_id: str
    expected_benefit: str
    potential_impact: str = "NONE_ON_HOST"
    dependencies: list[str] = Field(default_factory=list)
    recovery_prerequisites: list[str] = Field(default_factory=lambda: ["VERIFIED_FIXTURE_CHECKSUM"])
    approval_required: bool = True
    rollback_strategy: str = "RESTORE_FROM_QUARANTINE_OR_BACKUP"
    verification_requirements: list[str] = Field(default_factory=lambda: ["SHA256_MATCH"])
    state: str = "AWAITING_APPROVAL"
    approval_state: str = "PENDING"
    guardian_decision: str = "PENDING"
    approved_by: str | None = None
    created_at: float = Field(default_factory=time.time)
    expires_at: float = Field(default_factory=lambda: time.time() + 900.0)
    plan_hash: str = ""
    schema_version: str = SCHEMA_VERSION


class ReputationLookupResult(BaseModel):
    sha256: str
    classification: ReputationClass
    source: str
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    fresh: bool = True
    provenance: str = "metadata_only"
    notes: str = ""


class RiskAssessmentResult(BaseModel):
    endpoint_ref: str
    risk_category: str  # LOW | MODERATE | ELEVATED | HIGH | INSUFFICIENT_EVIDENCE
    heuristic_score: float = Field(ge=0.0, le=100.0)
    is_calibrated_probability: bool = False
    contributing_factors: list[dict[str, Any]] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    evidence_separation: dict[str, str] = Field(default_factory=dict)
    recommended_review: str
    limitations: str = "Heuristic composite only; NOT a calibrated probability."
    observed_at: float = Field(default_factory=time.time)


class FalsePositiveRecord(BaseModel):
    finding_id: str
    state: ReviewState = ReviewState.NEW
    operator: str = "system"
    rationale: str = ""
    suppressed_until: float | None = None
    modifies_av_exclusions: bool = False
    history: list[dict[str, Any]] = Field(default_factory=list)
