"""Typed domain models for TRINETRA v3.0 Phase 9.3 / 9.3.1 Detection Engineering."""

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


class EvalStatus(str, Enum):
    """Explicit 6-state evaluation semantics (Phase 9.3.1 Section 14)."""

    MATCH = "MATCH"
    NO_MATCH = "NO_MATCH"
    NOT_EVALUATED = "NOT_EVALUATED"
    INSUFFICIENT_FIELDS = "INSUFFICIENT_FIELDS"
    UNSUPPORTED = "UNSUPPORTED"
    ERROR = "ERROR"


class SourceTrustState(str, Enum):
    TRUSTED_VERIFIED = "TRUSTED_VERIFIED"
    COMMUNITY_VERIFIED_ARCHIVE = "COMMUNITY_VERIFIED_ARCHIVE"
    QUARANTINED_UNCONFIRMED_SOURCE = "QUARANTINED_UNCONFIRMED_SOURCE"
    UNAVAILABLE = "UNAVAILABLE"


class RuleApprovalState(str, Enum):
    DRAFT = "DRAFT"
    PENDING_REVIEW = "PENDING_REVIEW"
    APPROVED_OFFLINE_ONLY = "APPROVED_OFFLINE_ONLY"
    QUARANTINED = "QUARANTINED"
    DEPRECATED = "DEPRECATED"
    ROLLED_BACK = "ROLLED_BACK"


class AlertState(str, Enum):
    """Complete Phase 9.3.1 Section 15 alert lifecycle."""

    NEW = "NEW"
    TRIAGED = "TRIAGED"
    UNDER_REVIEW = "UNDER_REVIEW"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    CONFIRMED_BY_REVIEW = "CONFIRMED_BY_REVIEW"
    FALSE_POSITIVE = "FALSE_POSITIVE"
    BENIGN_EXPECTED = "BENIGN_EXPECTED"
    DUPLICATE = "DUPLICATE"
    SUPPRESSED = "SUPPRESSED"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


ALLOWED_ALERT_TRANSITIONS: dict[AlertState, set[AlertState]] = {
    AlertState.NEW: {
        AlertState.TRIAGED, AlertState.UNDER_REVIEW, AlertState.ACKNOWLEDGED,
        AlertState.FALSE_POSITIVE, AlertState.BENIGN_EXPECTED, AlertState.DUPLICATE,
        AlertState.SUPPRESSED,
    },
    AlertState.TRIAGED: {
        AlertState.UNDER_REVIEW, AlertState.ACKNOWLEDGED, AlertState.CONFIRMED_BY_REVIEW,
        AlertState.FALSE_POSITIVE, AlertState.BENIGN_EXPECTED, AlertState.DUPLICATE,
        AlertState.SUPPRESSED, AlertState.RESOLVED,
    },
    AlertState.UNDER_REVIEW: {
        AlertState.ACKNOWLEDGED, AlertState.CONFIRMED_BY_REVIEW, AlertState.FALSE_POSITIVE,
        AlertState.BENIGN_EXPECTED, AlertState.DUPLICATE, AlertState.SUPPRESSED,
        AlertState.RESOLVED,
    },
    AlertState.ACKNOWLEDGED: {
        AlertState.UNDER_REVIEW, AlertState.CONFIRMED_BY_REVIEW, AlertState.FALSE_POSITIVE,
        AlertState.BENIGN_EXPECTED, AlertState.RESOLVED, AlertState.CLOSED,
    },
    AlertState.CONFIRMED_BY_REVIEW: {
        AlertState.RESOLVED, AlertState.CLOSED, AlertState.UNDER_REVIEW,
    },
    AlertState.FALSE_POSITIVE: {AlertState.TRIAGED, AlertState.CLOSED},
    AlertState.BENIGN_EXPECTED: {AlertState.TRIAGED, AlertState.CLOSED},
    AlertState.DUPLICATE: {AlertState.CLOSED, AlertState.TRIAGED},
    AlertState.SUPPRESSED: {AlertState.NEW, AlertState.TRIAGED, AlertState.CLOSED},
    AlertState.RESOLVED: {AlertState.CLOSED, AlertState.UNDER_REVIEW},
    AlertState.CLOSED: {AlertState.UNDER_REVIEW},
}


class ReplayEvent(BaseModel):
    event_id: str
    timestamp: str
    source_type: str = "process_creation"
    product: str = "windows"
    category: str = "process_creation"
    service: str = ""
    host: str = "lab-host-01"
    scenario_id: str = ""
    is_malicious_label: bool | None = None
    expected_technique: str = ""
    split_bucket: str = "VALIDATION_FIXTURES"
    fields: dict[str, Any] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)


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
