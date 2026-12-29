"""Typed data contracts & strict evidence-separation enums for Phase 9.9F."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EvidenceClass(str, Enum):
    SYNTHETIC_SIMULATED = "SYNTHETIC_SIMULATED"
    CONTROLLED_FIXTURE = "CONTROLLED_FIXTURE"
    PREDICTED = "PREDICTED"
    HUMAN_REVIEWED = "HUMAN_REVIEWED"
    OPERATIONALLY_VERIFIED = "OPERATIONALLY_VERIFIED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class RecoveryStatus(str, Enum):
    RECOVERED_VERIFIED_FIXTURE = "RECOVERED_VERIFIED_FIXTURE"
    PARTIALLY_RECOVERED = "PARTIALLY_RECOVERED"
    NOT_RECOVERED = "NOT_RECOVERED"
    RECOVERY_FAILED = "RECOVERY_FAILED"
    ROLLBACK_REQUIRED = "ROLLBACK_REQUIRED"
    ROLLED_BACK = "ROLLED_BACK"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    INCONCLUSIVE = "INCONCLUSIVE"
    SIMULATED_RECOVERY = "SIMULATED_RECOVERY"
    PREDICTED_RECOVERY = "PREDICTED_RECOVERY"
    NOT_EVALUATED = "NOT_EVALUATED"


class RecommendationStatus(str, Enum):
    RECOMMENDED_FOR_REVIEW = "RECOMMENDED_FOR_REVIEW"
    ALTERNATIVE_FOR_REVIEW = "ALTERNATIVE_FOR_REVIEW"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
    HIGH_UNCERTAINTY = "HIGH_UNCERTAINTY"
    GUARDIAN_REQUIRED = "GUARDIAN_REQUIRED"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"
    BLOCKED_BY_POLICY = "BLOCKED_BY_POLICY"


class ActionSpec(BaseModel):
    action_id: str
    supported_environment: str
    preconditions: list[str]
    required_evidence: list[str]
    authorization_requirements: str
    risk_classification: str
    expected_effect: str
    rollback_strategy: str
    verification_strategy: str
    timeout_ms: int
    execution_eligibility: str
    research_only: bool = True


class InterventionRecord(BaseModel):
    intervention_id: str
    episode_id: str
    scenario_family: str
    environment_id: str
    fixture_version: str
    source_type: str
    evidence_class: EvidenceClass
    state_before: dict[str, float]
    observation_history: list[dict[str, float]] = Field(default_factory=list)
    available_actions: list[str]
    selected_action: str
    action_parameters: dict[str, Any] = Field(default_factory=dict)
    action_timestamp: str
    authorization_status: str = "RESEARCH_ONLY_ISOLATED"
    selection_method: str
    selection_probability: float
    control_group_id: str
    forecast_horizon: int = 1
    state_after: dict[str, float]
    outcome_reference: str
    verification_reference: str
    random_seed: int
    schema_version: str = "acwm-v3.9f"
    provenance_hash: str


class RecoveryOutcomeRecord(BaseModel):
    outcome_id: str
    intervention_id: str
    episode_id: str
    initial_health: float
    final_health: float
    initial_risk: float
    final_risk: float
    recovery_status: RecoveryStatus
    recovery_duration: float
    duration_unit: str = "ms"
    verification_method: str
    verification_timestamp: str
    verification_result: bool
    service_availability: float
    data_integrity: float
    configuration_integrity: float
    rollback_required: bool
    rollback_success: bool
    side_effects: float
    resource_cost: float
    confidence: float
    evidence_class: EvidenceClass
    provenance_hash: str
    schema_version: str = "acwm-v3.9f"
