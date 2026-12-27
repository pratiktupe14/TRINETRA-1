"""Typed Modular Schemas for TRINETRA v2.0 Phase 7.8 Cyber Digital Twin & Action World Model.

Note: Modular state spaces are kept separate from the legacy 280-D observational network model.
"""

from __future__ import annotations

import json
import time
import uuid
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class DefensiveActionType(str, Enum):
    NO_ACTION = "NO_ACTION"
    MONITOR_ONLY = "MONITOR_ONLY"
    ENDPOINT_CONTAINMENT = "ENDPOINT_CONTAINMENT"
    ENDPOINT_REINTEGRATION = "ENDPOINT_REINTEGRATION"
    FILE_QUARANTINE = "FILE_QUARANTINE"
    QUARANTINE_RESTORE = "QUARANTINE_RESTORE"
    FIREWALL_POLICY_CHANGE = "FIREWALL_POLICY_CHANGE"
    SERVICE_RECOVERY = "SERVICE_RECOVERY"
    APPLICATION_RECOVERY = "APPLICATION_RECOVERY"
    CONFIGURATION_REPAIR = "CONFIGURATION_REPAIR"
    SECURE_CODE_PATCH = "SECURE_CODE_PATCH"
    BACKUP_CREATION = "BACKUP_CREATION"
    VERIFIED_DATA_RESTORATION = "VERIFIED_DATA_RESTORATION"


class EvidenceClass(str, Enum):
    REAL_READ_ONLY_OBSERVATION = "REAL_READ_ONLY_OBSERVATION"
    ACTUAL_APPLICATION_FIXTURE_INTERVENTION = "ACTUAL_APPLICATION_FIXTURE_INTERVENTION"
    SIMULATED_INTERVENTION = "SIMULATED_INTERVENTION"
    SYNTHETIC_RESEARCH_EXPERIENCE = "SYNTHETIC_RESEARCH_EXPERIENCE"
    UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
    UNVERIFIED_OUTCOME = "UNVERIFIED_OUTCOME"


class RecommendationClass(str, Enum):
    SUPPORTED_RESEARCH_RECOMMENDATION = "SUPPORTED_RESEARCH_RECOMMENDATION"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    OOD_STATE = "OOD_STATE"
    UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
    ABSTAIN = "ABSTAIN"


SUPPORTED_FIXTURE_ACTIONS = frozenset({
    DefensiveActionType.NO_ACTION,
    DefensiveActionType.MONITOR_ONLY,
    DefensiveActionType.APPLICATION_RECOVERY,
    DefensiveActionType.SERVICE_RECOVERY,
    DefensiveActionType.CONFIGURATION_REPAIR,
    DefensiveActionType.ENDPOINT_CONTAINMENT,
    DefensiveActionType.VERIFIED_DATA_RESTORATION,
    DefensiveActionType.SECURE_CODE_PATCH,
})


class NetworkTwinState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    active_flows: float | None = None
    anomaly_score: float | None = None
    peer_reachable: float | None = None  # 1.0 yes, 0.0 restricted


class EndpointTwinState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    app_healthy: float | None = None  # 1.0 healthy, 0.0 failed
    service_available: float | None = None
    config_aligned: float | None = None
    file_integrity_ok: float | None = None
    cpu_percent: float | None = None
    ram_percent: float | None = None


class SecurityTwinState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contained: float | None = None
    vuln_present: float | None = None
    backup_verified: float | None = None
    threat_confirmed: float | None = None


class OperationalContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    criticality: Literal["LOW", "MEDIUM", "HIGH"] = "LOW"
    incident_state: str = "OPEN"
    management_channel_ok: bool = True
    authorized_scope: bool = True


class CyberDigitalTwinState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0.0"
    twin_id: str = Field(default_factory=lambda: f"TWIN-{uuid.uuid4().hex[:8].upper()}")
    timestamp: float = Field(default_factory=time.time)
    provenance: str = "trinetra_phase7_8_lab"
    network: NetworkTwinState = Field(default_factory=NetworkTwinState)
    endpoint: EndpointTwinState = Field(default_factory=EndpointTwinState)
    security: SecurityTwinState = Field(default_factory=SecurityTwinState)
    context: OperationalContext = Field(default_factory=OperationalContext)
    missing_mask: dict[str, bool] = Field(default_factory=dict)

    def to_feature_vector(self) -> tuple[list[float], list[bool]]:
        raw: list[float | None] = [
            self.network.peer_reachable,
            self.endpoint.app_healthy,
            self.endpoint.service_available,
            self.endpoint.config_aligned,
            self.endpoint.file_integrity_ok,
            self.security.contained,
            self.security.vuln_present,
            self.security.backup_verified,
        ]
        vals = [0.0 if v is None else float(v) for v in raw]
        mask = [v is not None for v in raw]
        return vals, mask


class ActionOutcomeRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    experience_id: str = Field(default_factory=lambda: f"EXP-{uuid.uuid4().hex[:8].upper()}")
    episode_id: str
    scenario_id: str
    seed: int = 42
    initial_state: CyberDigitalTwinState
    action: DefensiveActionType
    post_state: CyberDigitalTwinState
    verified_success: bool = False
    service_disruption: float = Field(default=0.0, ge=0.0, le=1.0)
    recovery_duration_ms: float = Field(default=0.0, ge=0.0)
    rollback_triggered: bool = False
    evidence_class: EvidenceClass = EvidenceClass.SYNTHETIC_RESEARCH_EXPERIENCE
    failure_reason: str | None = None
    created_ts: float = Field(default_factory=time.time)


def export_twin_schema(output_path: Path | None = None) -> dict[str, Any]:
    schema = CyberDigitalTwinState.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "TRINETRA v2.0 Cyber Digital Twin State Schema"
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return schema


def export_experience_schema(output_path: Path | None = None) -> dict[str, Any]:
    schema = ActionOutcomeRecord.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "TRINETRA v2.0 Action-Outcome Experience Schema"
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return schema
