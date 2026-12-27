"""Typed Contracts for Phase 7.4 Code Security & Secure Code Healing."""

from __future__ import annotations

import json
import time
import uuid
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class FindingStatus(str, Enum):
    POTENTIAL_VULNERABILITY = "POTENTIAL_VULNERABILITY"
    SCANNER_CONFIRMED_FINDING = "SCANNER_CONFIRMED_FINDING"
    MANUALLY_CONFIRMED = "MANUALLY_CONFIRMED"
    FALSE_POSITIVE = "FALSE_POSITIVE"
    ACCEPTED_RISK = "ACCEPTED_RISK"
    FIX_PROPOSED = "FIX_PROPOSED"
    FIX_VALIDATED = "FIX_VALIDATED"
    RESOLVED = "RESOLVED"
    REOPENED = "REOPENED"


class RepairLifecycleState(str, Enum):
    FINDING_CREATED = "FINDING_CREATED"
    DIAGNOSIS_PENDING = "DIAGNOSIS_PENDING"
    DIAGNOSED = "DIAGNOSED"
    PATCH_PROPOSED = "PATCH_PROPOSED"
    GUARDIAN_REVIEW = "GUARDIAN_REVIEW"
    APPROVAL_PENDING = "APPROVAL_PENDING"
    APPROVED = "APPROVED"
    APPLYING = "APPLYING"
    TESTING = "TESTING"
    VERIFICATION_PENDING = "VERIFICATION_PENDING"
    VERIFIED = "VERIFIED"
    READY_FOR_HUMAN_REVIEW = "READY_FOR_HUMAN_REVIEW"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    ROLLED_BACK = "ROLLED_BACK"
    ESCALATED = "ESCALATED"


class RepositoryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repo_id: str = Field(default_factory=lambda: f"REPO-{uuid.uuid4().hex[:8].upper()}")
    display_name: str = Field(..., min_length=1, max_length=128)
    authorized_path: str = Field(..., min_length=2, max_length=512)
    repo_type: Literal["LOCAL_GIT", "LOCAL_DIR"] = "LOCAL_GIT"
    git_available: bool = False
    branch: str = "UNKNOWN"
    commit_sha: str = "UNKNOWN"
    languages: list[str] = Field(default_factory=list)
    owner: str = "local_operator"
    scan_authorized: bool = True
    repair_authorized: bool = False
    registered_ts: float = Field(default_factory=time.time)
    last_scan_ts: float | None = None


class VulnerabilityFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_id: str = Field(default_factory=lambda: f"VULN-{uuid.uuid4().hex[:8].upper()}")
    repo_id: str
    scanner_provider: str = "trinetra_builtin_ast_sast"
    rule_id: str
    file_ref: str
    line_start: int = Field(default=1, ge=1)
    line_end: int = Field(default=1, ge=1)
    category: str
    cwe: str | None = None
    cve: str | None = None
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    priority: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    sanitized_evidence: str = Field(..., max_length=512)
    commit_sha: str = "UNKNOWN"
    remediation: str = ""
    status: FindingStatus = FindingStatus.SCANNER_CONFIRMED_FINDING
    dedup_key: str = ""
    detected_ts: float = Field(default_factory=time.time)


class SecretFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    secret_id: str = Field(default_factory=lambda: f"SEC-{uuid.uuid4().hex[:8].upper()}")
    repo_id: str
    category: str
    file_ref: str
    line_start: int = Field(default=1, ge=1)
    severity: Literal["MEDIUM", "HIGH", "CRITICAL"] = "HIGH"
    redacted_preview: str = "[REDACTED]"
    fingerprint_sha256: str = ""
    action_required: str = "Move secret to environment variable and rotate if live."
    status: str = "OPEN"
    detected_ts: float = Field(default_factory=time.time)


class DependencyComponent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    version: str = "UNKNOWN"
    ecosystem: Literal["PYPI", "NPM", "UNKNOWN"] = "UNKNOWN"
    manifest_ref: str
    relationship: Literal["DIRECT", "TRANSITIVE", "UNKNOWN"] = "DIRECT"
    vulnerability_status: Literal["KNOWN_ADVISORY", "UNKNOWN_OFFLINE", "NO_LOCAL_MATCH"] = "UNKNOWN_OFFLINE"


class PatchProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patch_id: str = Field(default_factory=lambda: f"PATCH-{uuid.uuid4().hex[:8].upper()}")
    finding_ids: list[str]
    repo_id: str
    source_commit: str
    affected_files: list[str]
    mode: Literal["DETERMINISTIC", "AI_ASSISTED"] = "DETERMINISTIC"
    unified_diff: str
    explanation: str
    expected_security_improvement: str
    expected_functional_impact: str = "LOW"
    test_plan: list[str] = Field(default_factory=list)
    risk_classification: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    approval_required: bool = True
    patch_hash: str
    state: RepairLifecycleState = RepairLifecycleState.PATCH_PROPOSED
    replacement_map: dict[str, list[dict[str, str]]] = Field(default_factory=dict)
    created_ts: float = Field(default_factory=time.time)


def export_vulnerability_schema(output_path: Path | None = None) -> dict[str, Any]:
    schema = VulnerabilityFinding.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "TRINETRA v2.0 Vulnerability Finding Schema"
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return schema
