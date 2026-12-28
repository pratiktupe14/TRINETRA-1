"""RecoveryOutcome data contract with strict evidence-origin & verification rules."""

from __future__ import annotations

from typing import Any

from pydantic import Field, model_validator

from shield_rca.v3.contracts.base import EvidenceOrigin, V3ContractBase


class RecoveryOutcome(V3ContractBase):
    recovery_id: str = Field(..., min_length=1, max_length=128)
    intervention_id: str = Field(..., min_length=1, max_length=128)
    episode_id: str = Field(..., min_length=1, max_length=128)
    recovery_action: str = Field(..., min_length=1, max_length=128)
    health_before: float = Field(..., ge=0.0, le=1.0)
    health_after: float = Field(..., ge=0.0, le=1.0)
    recovery_duration_ms: float = Field(..., ge=0.0)
    service_availability: float = Field(..., ge=0.0, le=1.0)
    integrity_status: str = Field(..., min_length=1, max_length=64)
    verification_status: str = Field(..., min_length=1, max_length=64)
    recovery_outcome: str = Field(..., min_length=1, max_length=64)
    recurrence_observed: bool = False
    recurrence_window: str | None = None
    rollback_required: bool = False
    rollback_status: str = "NOT_REQUIRED"
    human_intervention_required: bool = False
    evidence_origin: EvidenceOrigin
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate_recovery_consistency(self) -> "RecoveryOutcome":
        if self.recovery_outcome.upper() == "VERIFIED_RECOVERED":
            if self.verification_status.upper() not in {"VERIFIED", "PASSED", "OK"}:
                raise ValueError("VERIFIED_RECOVERED requires verification_status in {VERIFIED, PASSED, OK}.")
            if self.evidence_origin == EvidenceOrigin.SIMULATED:
                raise ValueError("Simulated outcomes cannot be labeled VERIFIED_RECOVERED; use SIMULATED_RECOVERED.")
        if self.rollback_required and self.rollback_status.upper() == "NOT_REQUIRED":
            raise ValueError("rollback_required=True requires a non-default rollback_status.")
        return self
