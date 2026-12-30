"""Typed Pydantic v2 contracts for Phase 9.14 Source Code Intelligence & Repair."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from pydantic import BaseModel, Field

from .config import LanguageId, RepairState, SCHEMA_VERSION


def canonical_plan_hash(
    payload: dict[str, Any],
    exclude: tuple[str, ...] = ("plan_hash", "state", "approval_state", "approved_by", "guardian_decision"),
) -> str:
    clean = {k: v for k, v in payload.items() if k not in exclude}
    return hashlib.sha256(json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


class ProjectSpec(BaseModel):
    project_id: str
    name: str
    language: LanguageId
    framework: str = "unknown"
    package_manager: str = "unknown"
    root_path: str
    environment_type: str = "DISPOSABLE_FIXTURE"
    test_available: bool = False
    license_hint: str = "UNKNOWN"
    runtime_requirement: str = "unspecified"
    manifest_files: list[str] = Field(default_factory=list)
    lockfiles: list[str] = Field(default_factory=list)
    unsupported_manifests: list[str] = Field(default_factory=list)
    dependency_count: int = 0
    last_verified_state: str = "REGISTERED_READ_ONLY"
    schema_version: str = SCHEMA_VERSION


class DependencyRecord(BaseModel):
    name: str
    ecosystem: str
    version: str | None = None
    constraint: str = ""
    relationship: str = "direct"  # direct | transitive | unknown
    purl: str | None = None
    license_evidence: str = "UNKNOWN"
    source_provenance: str
    manifest_hash: str
    advisory_refs: list[str] = Field(default_factory=list)


class AdvisoryRecord(BaseModel):
    advisory_id: str
    aliases: list[str] = Field(default_factory=list)
    cwe_refs: list[str] = Field(default_factory=list)
    vendor_refs: list[str] = Field(default_factory=list)
    ecosystem: str
    package_name: str
    affected_range: str = "UNKNOWN"
    fixed_version: str | None = None  # Never fabricated!
    withdrawn: bool = False
    conflicting_records: bool = False
    vex_status: str = "UNDER_INVESTIGATION"
    kev_status: bool = False
    epss_score: float | None = None
    cvss_score: float | None = None
    severity_band: str = "UNKNOWN"
    exploitability_band: str = "UNKNOWN"
    applicability: str = "UNKNOWN"
    remediation_urgency: str = "REVIEW_REQUIRED"
    uncertainty_note: str = ""


class RepairTemplate(BaseModel):
    template_id: str
    category: str
    title: str
    supported_language: str
    deterministic_only: bool = True
    ai_generated: bool = False
    compatibility_risk: str = "LOW"
    test_requirement: str = "RUN_ALLOWLISTED_FIXTURE_CHECK"
    description: str


class RepairPlan(BaseModel):
    plan_id: str
    project_id: str
    fixture_id: str
    finding_id: str
    template_id: str
    evidence_refs: list[str] = Field(default_factory=list)
    affected_files: list[str] = Field(default_factory=list)
    proposed_change_summary: str
    before_hashes: dict[str, str] = Field(default_factory=dict)
    after_hashes: dict[str, str] = Field(default_factory=dict)
    expected_outcome: str
    compatibility_risk: str = "LOW"
    test_requirements: list[str] = Field(default_factory=list)
    backup_required: bool = True
    rollback_strategy: str = "RESTORE_VERIFIED_PHASE9_13_BACKUP"
    deterministic_template_used: bool = True
    ai_generated: bool = False
    guardian_decision: str = "PENDING"
    approval_state: str = "PENDING"
    state: RepairState = RepairState.PROPOSED
    approved_by: str | None = None
    created_at: float = Field(default_factory=time.time)
    expires_at: float = Field(default_factory=lambda: time.time() + 900.0)
    plan_hash: str = ""
    schema_version: str = SCHEMA_VERSION
