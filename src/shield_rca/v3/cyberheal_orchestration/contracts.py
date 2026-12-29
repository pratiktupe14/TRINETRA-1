"""Versioned Pydantic v2 contracts for messages, plans, approvals, verification & learning."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import BaseModel, Field

from .config import ApprovalState, EvidenceClass, MessageType, VerificationResult


def compute_plan_hash(plan_dict: dict[str, Any]) -> str:
    clean = {k: v for k, v in plan_dict.items() if k != "plan_hash"}
    return hashlib.sha256(json.dumps(clean, sort_keys=True, default=str).encode("utf-8")).hexdigest()


class AgentMessage(BaseModel):
    message_id: str
    workflow_id: str
    incident_id: str
    task_id: str
    sender_agent: str
    recipient_agent: str
    message_type: MessageType
    created_at: float
    expires_at: float
    correlation_id: str
    causation_id: str | None = None
    evidence_references: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    uncertainty: float = Field(ge=0.0, le=1.0, default=0.5)
    payload: dict[str, Any] = Field(default_factory=dict)
    schema_version: str = "cho-v3.10"
    authorization_context: str = "RESEARCH_ONLY_ISOLATED"
    idempotency_key: str


class EvidenceItem(BaseModel):
    evidence_id: str
    source_domain: str
    evidence_class: EvidenceClass
    namespace: str = "default_fixture"
    confidence: float = Field(ge=0.0, le=1.0)
    freshness_seconds: float = 0.0
    summary: str
    attributes: dict[str, Any] = Field(default_factory=dict)


class DiagnosisResult(BaseModel):
    workflow_id: str
    incident_summary: str
    affected_fixture: str
    observed_symptoms: list[str]
    verified_evidence_ids: list[str]
    missing_evidence: list[str]
    conflicting_evidence: list[str]
    candidate_root_causes: list[dict[str, Any]]
    confidence: float = Field(ge=0.0, le=1.0)
    alternative_explanations: list[str]
    recommended_investigation: str
    human_review_required: bool
    causality_claimed: bool = False


class RecoveryPlan(BaseModel):
    plan_id: str
    workflow_id: str
    incident_id: str
    plan_version: int = 1
    candidate_actions: list[str]
    selected_fixture_action: str
    target_fixture_id: str
    action_dependencies: dict[str, list[str]] = Field(default_factory=dict)
    preconditions: list[str] = Field(default_factory=list)
    expected_outcome: str
    predicted_recovery_duration_ms: float = 0.0
    expected_side_effects: float = 0.0
    uncertainty: float = 0.0
    risk_classification: str = "MEDIUM"
    required_approval: bool = True
    verification_strategy: str
    rollback_strategy: str
    expires_at: float
    evidence_references: list[str] = Field(default_factory=list)
    plan_hash: str = ""
    created_by_agent: str = "PlannerAgent"


class ApprovalRecord(BaseModel):
    approval_id: str
    workflow_id: str
    plan_id: str
    plan_hash: str
    plan_version: int
    action_id: str
    fixture_id: str
    operator_identity: str
    approved_at: float | None = None
    expires_at: float
    max_executions: int = 1
    consumed_count: int = 0
    state: ApprovalState = ApprovalState.PENDING
    rationale: str = ""


class VerificationRecord(BaseModel):
    verification_id: str
    workflow_id: str
    execution_id: str
    verifier_agent: str = "VerifierAgent"
    result: VerificationResult
    checks_run: dict[str, bool]
    evidence_class: EvidenceClass = EvidenceClass.MEASURED_FIXTURE
    notes: str = ""
    checked_at: float


class RollbackRecord(BaseModel):
    rollback_id: str
    workflow_id: str
    execution_id: str
    snapshot_ref: str
    reason: str
    success: bool
    final_integrity_ok: bool
    duration_ms: float
    recorded_at: float
