"""Typed unified prediction evidence contracts, central model registry & decision packets (Phase 9.9G)."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from pydantic import BaseModel, Field

from .config import DecisionStatus, DistributionStatus, ModelLifecycle


class UnifiedPredictionEvidence(BaseModel):
    prediction_id: str
    source_domain: str
    source_namespace: str
    model_id: str
    model_version: str
    dataset_version: str
    evidence_class: str = "PREDICTED"
    observation_cutoff: float
    prediction_time: float
    forecast_horizon: int
    horizon_unit: str = "window_step"
    predicted_state: dict[str, Any] = Field(default_factory=dict)
    risk_estimate: float = Field(ge=0.0, le=1.0)
    uncertainty: float = Field(ge=0.0, le=1.0)
    calibration_status: str = "UNCALIBRATED"
    distribution_status: DistributionStatus = DistributionStatus.UNKNOWN_DISTRIBUTION
    supporting_evidence: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    attribution: str = ""
    lineage: list[str] = Field(default_factory=list)
    expires_at: float
    authorization_status: str = "RESEARCH_ONLY_NO_EXECUTION"


class CentralModelEntry(BaseModel):
    model_id: str
    group: str
    arch: str
    domain: str
    version: str = "v3.0"
    feature_contract: str
    action_contract: str = "NONE"
    seed: int = 42
    params: int = 0
    checkpoint_sha256: str = ""
    lifecycle: ModelLifecycle = ModelLifecycle.REGISTERED
    deployment_eligibility: str = "RESEARCH_ONLY"
    calibration_status: str = "UNCALIBRATED"
    known_limitations: str = ""


def build_decision_packet(
    *,
    prediction: UnifiedPredictionEvidence,
    candidate_actions: list[str],
    now: float | None = None,
) -> dict[str, Any]:
    """Assemble explainable unified decision packet with strict expiration & abstention rules."""
    ts = time.time() if now is None else now
    if prediction.expires_at <= ts:
        status = DecisionStatus.ABSTAINED
        why = "Prediction expired; refusing stale advisory."
    elif prediction.distribution_status in (DistributionStatus.SEVERE_SHIFT, DistributionStatus.UNKNOWN_DISTRIBUTION):
        status = DecisionStatus.ABSTAINED
        why = f"Distribution status={prediction.distribution_status.value}; human review required."
    elif prediction.uncertainty > 0.35:
        status = DecisionStatus.INVESTIGATE
        why = f"High uncertainty ({prediction.uncertainty:.2f} > 0.35)."
    elif prediction.risk_estimate >= 0.75:
        status = DecisionStatus.GUARDIAN_REQUIRED
        why = "Elevated risk estimate; Guardian policy review mandatory before any action."
    else:
        status = DecisionStatus.OBSERVE
        why = "Within nominal uncertainty; continue passive observation."

    # Guarantee NO_ACTION alternative and never convert PREDICTED -> OBSERVED
    alts = list(dict.fromkeys(["NO_ACTION"] + candidate_actions))
    pkt_id = "dpkt_" + hashlib.sha256(f"{prediction.prediction_id}|{status.value}".encode()).hexdigest()[:12]
    return {
        "packet_id": pkt_id,
        "prediction_id": prediction.prediction_id,
        "evidence_class": "PREDICTED",
        "promoted_to_observed": False,
        "decision_status": status.value,
        "rationale": why,
        "candidate_actions": alts,
        "missing_evidence": prediction.missing_fields,
        "calibration_status": prediction.calibration_status,
        "distribution_status": prediction.distribution_status.value,
        "what_happened": f"Signal from {prediction.source_domain} ({prediction.model_id}).",
        "what_may_happen_next": f"Projected risk {prediction.risk_estimate:.2f} over {prediction.forecast_horizon} {prediction.horizon_unit}.",
        "guardian_required": True,
        "host_execution_enabled": False,
        "verification_required": "Independent OBSERVED telemetry corroboration mandatory.",
        "rollback_note": "Advisory-only; zero automated host changes.",
    }


def prevent_circular_promotion(ev: UnifiedPredictionEvidence) -> UnifiedPredictionEvidence:
    """Enforce invariant: repeated correlation NEVER upgrades PREDICTED to OBSERVED."""
    if ev.evidence_class != "PREDICTED":
        return ev.model_copy(update={"evidence_class": "PREDICTED"})
    return ev


def check_feature_compatibility(model_a: CentralModelEntry, model_b: CentralModelEntry) -> dict[str, Any]:
    """Never zero-pad incompatible feature spaces."""
    compat = model_a.feature_contract == model_b.feature_contract
    return {
        "model_a": model_a.model_id, "model_b": model_b.model_id,
        "compatible": compat,
        "zero_padding_allowed": False,
        "reason": "Identical feature contract." if compat else f"Incompatible ({model_a.feature_contract} vs {model_b.feature_contract}); zero-padding prohibited.",
    }
