"""Typed enums for Phase 9.2 Threat Intelligence."""

from __future__ import annotations

from enum import Enum


class IndicatorType(str, Enum):
    IPV4 = "IPV4"
    IPV6 = "IPV6"
    DOMAIN = "DOMAIN"
    URL = "URL"
    SHA256 = "SHA256"
    SHA1 = "SHA1"
    MD5 = "MD5"


class ConfidenceCategory(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    UNKNOWN = "UNKNOWN"
    CONFLICTING = "CONFLICTING"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class ControlCoverageState(str, Enum):
    DOCUMENTED = "DOCUMENTED"
    IMPLEMENTED = "IMPLEMENTED"
    FIXTURE_VALIDATED = "FIXTURE_VALIDATED"
    OPERATIONALLY_VALIDATED = "OPERATIONALLY_VALIDATED"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class FreshnessState(str, Enum):
    CURRENT = "CURRENT"
    STALE = "STALE"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    UNKNOWN = "UNKNOWN"
    PARTIAL = "PARTIAL"
