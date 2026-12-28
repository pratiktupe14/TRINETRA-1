"""DefensiveIntervention data contract with strict evidence-origin separation."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field, model_validator

from shield_rca.v3.contracts.base import EvidenceOrigin, V3ContractBase


class DefensiveIntervention(V3ContractBase):
    intervention_id: str = Field(..., min_length=1, max_length=128)
    episode_id: str = Field(..., min_length=1, max_length=128)
    timestamp: datetime
    environment_type: str = Field(..., min_length=1, max_length=64)
    evidence_origin: EvidenceOrigin
    state_before: dict[str, Any]
    incident_type: str = Field(..., min_length=1, max_length=128)
    verified_root_cause: str = Field(..., min_length=1, max_length=512)
    proposed_action: str = Field(..., min_length=1, max_length=128)
    action_taken: str = Field(..., min_length=1, max_length=128)
    approval_reference: str | None = None
    guardian_decision: dict[str, Any] = Field(default_factory=dict)
    control_group_reference: str | None = None
    state_after: dict[str, Any] | None = None
    verification_reference: str | None = None
    side_effects: list[str] = Field(default_factory=list)
    rollback_reference: str | None = None
    uncertainty: float | None = Field(default=None, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _enforce_origin_and_governance(self) -> "DefensiveIntervention":
        env_up = self.environment_type.upper()
        if self.evidence_origin == EvidenceOrigin.SIMULATED and "HOST" in env_up:
            raise ValueError("Simulated evidence cannot claim a physical-host environment_type.")
        if self.evidence_origin == EvidenceOrigin.AUTHORIZED_ENDPOINT and not self.approval_reference:
            raise ValueError("Authorized endpoint interventions require an explicit approval_reference.")
        if not self.guardian_decision:
            raise ValueError("guardian_decision is mandatory on every DefensiveIntervention record.")
        return self
