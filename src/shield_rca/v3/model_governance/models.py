"""Typed Pydantic v2 contracts for TRINETRA v3.0 Phase 9.18 Model Governance."""

from __future__ import annotations

import time
from typing import Any

from pydantic import BaseModel, Field

from .config import (
    DataQualityStatus,
    DriftType,
    EvidenceClass,
    ModelLifecycle,
    OodStatus,
    PromotionState,
)


class ModelRegistryEntry(BaseModel):
    model_id: str
    model_version: str = "v3.0"
    architecture: str
    task: str
    source_group: str
    feature_contract: str
    input_dim: int | None = None
    output_dim: int | None = None
    training_dataset: str = "UNKNOWN"
    validation_dataset: str = "UNKNOWN"
    test_dataset: str = "HISTORICAL_EVAL"
    random_seed: int | None = None
    training_duration_s: float | None = None
    param_count: int | None = None
    artifact_path: str = ""
    artifact_sha256: str = ""
    reload_status: str = "NOT_TESTED"
    numerical_finite: bool | None = None
    parent_model_id: str | None = None
    dataset_version_id: str | None = None
    feature_fingerprint: str | None = None
    config_version: str = "default"
    evaluation_version: str = "none"
    lifecycle: ModelLifecycle = ModelLifecycle.DISCOVERED
    deployment_classification: str = "RESEARCH_ONLY"
    rejection_rationale: str = ""
    rollback_ref: str | None = None
    registered_at: float = Field(default_factory=time.time)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetVersionEntry(BaseModel):
    dataset_id: str
    source_version: str
    raw_source_hash: str = ""
    processed_hash: str = ""
    feature_schema: str
    row_count: int = 0
    missing_values: int = 0
    duplicate_count: int = 0
    label_available: bool = False
    session_boundaries: str = "UNSPECIFIED"
    split_summary: dict[str, int] = Field(default_factory=dict)
    license_status: str = "RESEARCH_AUTHORIZED"
    privacy_classification: str = "PUBLIC_OR_SYNTHETIC"
    provenance: str = ""
    created_at: float = Field(default_factory=time.time)


class FeatureSchemaEntry(BaseModel):
    contract_id: str
    dim: int
    dtype: str
    domain: str
    feature_names: list[str]
    units: str
    missing_policy: str
    fingerprint_sha256: str


class DataQualityReport(BaseModel):
    dataset_id: str
    status: DataQualityStatus
    row_count: int
    checks: dict[str, Any]
    issues: list[str] = Field(default_factory=list)


class DriftReport(BaseModel):
    report_id: str
    model_id: str
    drift_type: DriftType
    reference_period: str
    evaluation_period: str
    n_reference: int
    n_evaluation: int
    psi_mean: float | None = None
    psi_max: float | None = None
    js_divergence_mean: float | None = None
    wasserstein_mean: float | None = None
    ks_stat_max: float | None = None
    missingness_delta: float | None = None
    prediction_drift_psi: float | None = None
    residual_error_delta: float | None = None
    bonferroni_alpha: float | None = None
    effect_size_note: str = ""
    details: dict[str, Any] = Field(default_factory=dict)


class TrainingProposal(BaseModel):
    proposal_id: str
    target_model_id: str
    dataset_id: str
    feature_contract: str
    trigger_reason: str
    quality_status: DataQualityStatus
    resource_eligible: bool
    auto_started: bool = False
    operator_authorized: bool = False
    status: str = "PENDING_AUTHORIZATION"
    created_at: float = Field(default_factory=time.time)


class PromotionDecision(BaseModel):
    decision_id: str
    model_id: str
    from_state: PromotionState
    to_state: PromotionState
    target_scope: str = "RESEARCH_ONLY"
    production_promotion_blocked: bool = True
    checks_passed: list[str] = Field(default_factory=list)
    checks_failed: list[str] = Field(default_factory=list)
    operator: str = "unauthenticated"
    rationale: str = ""
    rollback_ref: str | None = None
    decided_at: float = Field(default_factory=time.time)


class ExperimentRow(BaseModel):
    id: str
    group: str
    evidence_class: EvidenceClass
    title: str
    preconditions: str
    expected: str
    actual: str
    status: str
    duration_ms: float
    rss_mb: float
    blocker_reason: str = ""
    metrics: dict[str, Any] = Field(default_factory=dict)
