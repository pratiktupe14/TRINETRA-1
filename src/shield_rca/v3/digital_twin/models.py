"""Typed Pydantic v2 contracts for Phase 9.17 Unified Cybersecurity Digital Twin."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from pydantic import BaseModel, Field

from .config import EntityCategory, EvidenceClass, RelationshipType, SCHEMA_VERSION


def canonical_hash(obj: dict[str, Any], exclude: tuple[str, ...] = ("state_hash", "plan_hash", "snapshot_hash")) -> str:
    clean = {k: v for k, v in obj.items() if k not in exclude}
    return hashlib.sha256(json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


class TwinEntity(BaseModel):
    entity_id: str
    display_label: str
    source_namespace: str
    tenant_namespace: str = "tenant_research_default"
    domain: str
    category: EntityCategory
    source_ref: str
    evidence_class: EvidenceClass = EvidenceClass.OBSERVED
    observed_ts: float | None = None
    observed_relative_s: float | None = None  # For LANL relative timestamps!
    ingestion_ts: float = Field(default_factory=time.time)
    valid_until_ts: float | None = None
    freshness_status: str = "FRESH"
    confidence_note: str = ""
    state: str = "HEALTHY"
    state_version: int = 1
    privacy_class: str = "PSEUDONYMOUS_METADATA"
    attributes: dict[str, Any] = Field(default_factory=dict)


class TwinRelationship(BaseModel):
    rel_id: str
    src_id: str
    dst_id: str
    rel_type: RelationshipType
    tenant_namespace: str = "tenant_research_default"
    evidence_class: EvidenceClass = EvidenceClass.OBSERVED
    source_ref: str
    observed_ts: float | None = None
    valid_until_ts: float | None = None


class TwinSnapshot(BaseModel):
    snapshot_id: str
    version: int
    parent_snapshot_id: str | None = None
    is_simulation_branch: bool = False
    created_at: float = Field(default_factory=time.time)
    entity_count: int = 0
    relationship_count: int = 0
    entities: dict[str, dict[str, Any]] = Field(default_factory=dict)
    relationships: list[dict[str, Any]] = Field(default_factory=list)
    snapshot_hash: str = ""
    schema_version: str = SCHEMA_VERSION


class TwinSimulationResult(BaseModel):
    simulation_id: str
    base_snapshot_id: str
    scenario_id: str
    assumptions: dict[str, Any] = Field(default_factory=dict)
    evidence_class: EvidenceClass = EvidenceClass.SIMULATED
    impacted_entities: list[str] = Field(default_factory=list)
    critical_services_preserved: bool = True
    state_delta: list[dict[str, Any]] = Field(default_factory=list)
    packets_generated: int = 0
    host_commands_executed: int = 0
    reproducible_hash: str = ""
