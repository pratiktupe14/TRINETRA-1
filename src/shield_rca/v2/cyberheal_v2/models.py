"""Typed Unified Contracts for TRINETRA v2.0 Phase 7.9 Governed CyberHeal Orchestration."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AutonomyLevel(str, Enum):
    LEVEL_0_OBSERVATION = "LEVEL_0_OBSERVATION"
    LEVEL_1_ADVISORY = "LEVEL_1_ADVISORY"
    LEVEL_2_HUMAN_APPROVED_FIXTURE = "LEVEL_2_HUMAN_APPROVED_FIXTURE"
    LEVEL_3_GOVERNED_LAB_WORKFLOW = "LEVEL_3_GOVERNED_LAB_WORKFLOW"
    LEVEL_4_PRODUCTION_AUTONOMOUS_DISABLED = "DESIGN_ONLY_DISABLED"


class CapabilityClass(str, Enum):
    READ_ONLY = "READ_ONLY"
    RESEARCH_ADVISORY = "RESEARCH_ADVISORY"
    SIMULATED = "SIMULATED"
    AUTHORIZED_FIXTURE_ONLY = "AUTHORIZED_FIXTURE_ONLY"
    HOST_DISABLED = "HOST_DISABLED"
    UNAVAILABLE = "UNAVAILABLE"


class TriageOutcome(str, Enum):
    MONITOR_ONLY = "MONITOR_ONLY"
    INVESTIGATION_REQUIRED = "INVESTIGATION_REQUIRED"
    RESPONSE_PLAN_REQUIRED = "RESPONSE_PLAN_REQUIRED"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    ESCALATION_REQUIRED = "ESCALATION_REQUIRED"


class ExecutionOutcomeState(str, Enum):
    PROPOSED = "PROPOSED"
    AUTHORIZED = "AUTHORIZED"
    EXECUTED_IN_FIXTURE = "EXECUTED_IN_FIXTURE"
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"
    ROLLED_BACK = "ROLLED_BACK"
    ROLLBACK_FAILED = "ROLLBACK_FAILED"
    ESCALATED = "ESCALATED"
    BLOCKED = "BLOCKED"
    CANCELLED = "CANCELLED"
    ABSTAINED = "ABSTAINED"


class UnifiedIncidentEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = "2.0.0"
    incident_id: str = Field(default_factory=lambda: f"UINC-{uuid.uuid4().hex[:8].upper()}")
    category: str = "CROSS_DOMAIN_SECURITY"
    affected_assets: list[str] = Field(default_factory=list)
    evidence_sources: list[str] = Field(default_factory=list)
    evidence_timestamp: float = Field(default_factory=time.time)
    severity: Literal["INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    confirmed_observations: list[str] = Field(default_factory=list)
    inferred_relationships: list[str] = Field(default_factory=list)
    unsupported_hypotheses: list[str] = Field(default_factory=list)
    correlation_class: Literal["OBSERVED_RELATIONSHIP", "STATISTICAL_ASSOCIATION", "CONFIRMED_FIXTURE_CAUSAL_RELATIONSHIP", "UNVERIFIED_HYPOTHESIS"] = "OBSERVED_RELATIONSHIP"
    triage_outcome: TriageOutcome = TriageOutcome.INVESTIGATION_REQUIRED


class ResponsePlanStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_id: str
    capability_id: str
    target_id: str
    depends_on: list[str] = Field(default_factory=list)
    execution_mode: CapabilityClass = CapabilityClass.AUTHORIZED_FIXTURE_ONLY
    rollback_supported: bool = True


class UnifiedResponsePlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_id: str = Field(default_factory=lambda: f"UPLAN-{uuid.uuid4().hex[:8].upper()}")
    incident_id: str
    objective: str
    authorized_scope: str
    steps: list[ResponsePlanStep] = Field(default_factory=list)
    autonomy_level: AutonomyLevel = AutonomyLevel.LEVEL_2_HUMAN_APPROVED_FIXTURE
    approval_ref: str | None = None
    expires_at: float = Field(default_factory=lambda: time.time() + 900.0)
    idempotency_key: str = Field(default_factory=lambda: f"UPIDEM-{uuid.uuid4().hex[:12].upper()}")
    plan_hash: str = ""

    @model_validator(mode="after")
    def _hash(self) -> "UnifiedResponsePlan":
        if not self.plan_hash:
            canonical = json.dumps(
                {
                    "plan_id": self.plan_id,
                    "incident_id": self.incident_id,
                    "authorized_scope": self.authorized_scope,
                    "autonomy_level": self.autonomy_level.value,
                    "steps": [s.model_dump() for s in self.steps],
                    "idempotency_key": self.idempotency_key,
                    "expires_at": round(float(self.expires_at), 3),
                },
                sort_keys=True,
                separators=(",", ":"),
            )
            self.plan_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return self


def export_unified_incident_schema(output_path: Path | None = None) -> dict[str, Any]:
    s = UnifiedIncidentEnvelope.model_json_schema()
    s["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    s["title"] = "TRINETRA v2.0 Unified Incident Intelligence Schema"
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(s, indent=2), encoding="utf-8")
    return s


def export_response_plan_schema(output_path: Path | None = None) -> dict[str, Any]:
    s = UnifiedResponsePlan.model_json_schema()
    s["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    s["title"] = "TRINETRA v2.0 Unified Response Plan Schema"
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(s, indent=2), encoding="utf-8")
    return s
