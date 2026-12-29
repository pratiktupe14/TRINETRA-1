"""Typed domain models for TRINETRA v3.0 Phase 9.3 Detection Engineering."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class RuleFormat(str, Enum):
    SIGMA_YAML = "SIGMA_YAML"
    ELASTIC_TOML_EQL = "ELASTIC_TOML_EQL"
    ELASTIC_YARA = "ELASTIC_YARA"
    YARA_COMMUNITY = "YARA_COMMUNITY"
    CUSTOM_SIGMA = "CUSTOM_SIGMA"
    CUSTOM_YARA = "CUSTOM_YARA"


class RuleSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFORMATIONAL = "INFORMATIONAL"
    UNKNOWN = "UNKNOWN"


class AlertState(str, Enum):
    NEW = "NEW"
    TRIAGED = "TRIAGED"
    INVESTIGATING = "INVESTIGATING"
    ESCALATED = "ESCALATED"
    RESOLVED = "RESOLVED"
    FALSE_POSITIVE = "FALSE_POSITIVE"
    SUPPRESSED = "SUPPRESSED"


ALLOWED_ALERT_TRANSITIONS: dict[AlertState, set[AlertState]] = {
    AlertState.NEW: {
        AlertState.TRIAGED,
        AlertState.INVESTIGATING,
        AlertState.ESCALATED,
        AlertState.FALSE_POSITIVE,
        AlertState.SUPPRESSED,
    },
    AlertState.TRIAGED: {
        AlertState.INVESTIGATING,
        AlertState.ESCALATED,
        AlertState.RESOLVED,
        AlertState.FALSE_POSITIVE,
        AlertState.SUPPRESSED,
    },
    AlertState.INVESTIGATING: {
        AlertState.ESCALATED,
        AlertState.RESOLVED,
        AlertState.FALSE_POSITIVE,
        AlertState.SUPPRESSED,
    },
    AlertState.ESCALATED: {
        AlertState.INVESTIGATING,
        AlertState.RESOLVED,
        AlertState.FALSE_POSITIVE,
    },
    AlertState.RESOLVED: {AlertState.INVESTIGATING},
    AlertState.FALSE_POSITIVE: {AlertState.TRIAGED},
    AlertState.SUPPRESSED: {AlertState.NEW, AlertState.TRIAGED},
}


class DetectionSourceRecord(BaseModel):
    source_id: str
    display_name: str
    rule_format: RuleFormat
    source_path: str
    license: str
    commercial_use_status: str = "CHECK_TERMS"
    integrity_status: str
    sha256_or_tree_hash: str
    archive_size_bytes: int = 0
    rule_files_total: int = 0
    unique_rule_count: int = 0
    duplicate_count: int = 0
    compiled_count: int = 0
    skipped_unsupported_count: int = 0
    engine_name: str = ""
    engine_version: str = ""
    snapshot_info: str = ""
    safety_notes: str = ""
    updated_at: str = ""


class DetectionRuleRecord(BaseModel):
    rule_uid: str
    source_id: str
    rule_id: str
    title: str
    rule_format: RuleFormat
    severity: RuleSeverity = RuleSeverity.UNKNOWN
    status: str = "unknown"
    os_targets: list[str] = Field(default_factory=list)
    logsource_product: str = ""
    logsource_category: str = ""
    logsource_service: str = ""
    attack_techniques: list[str] = Field(default_factory=list)
    attack_tactics: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    folder_bucket: str = ""
    relative_path: str = ""
    license: str = ""
    is_duplicate: bool = False
    is_deprecated: bool = False
    has_sequence_logic: bool = False
    action_suppressed_count: int = 0
    compile_status: str = "METADATA_ONLY"
    raw_snippet: str = ""
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class ReplayEvent(BaseModel):
    event_id: str
    timestamp: str
    source_type: str = "process_creation"
    product: str = "windows"
    category: str = "process_creation"
    service: str = ""
    host: str = "lab-host-01"
    scenario_id: str = ""
    is_malicious_label: bool = False
    expected_technique: str = ""
    fields: dict[str, Any] = Field(default_factory=dict)


def normalize_severity(raw: str | None) -> RuleSeverity:
    val = (raw or "").strip().lower()
    if val in {"critical", "crit"}:
        return RuleSeverity.CRITICAL
    if val in {"high", "severe"}:
        return RuleSeverity.HIGH
    if val in {"medium", "med", "moderate"}:
        return RuleSeverity.MEDIUM
    if val in {"low", "minor"}:
        return RuleSeverity.LOW
    if val in {"informational", "info"}:
        return RuleSeverity.INFORMATIONAL
    return RuleSeverity.UNKNOWN
