"""Versioned constants, health/outcome enums & safety invariants (Phase 9.12)."""

from __future__ import annotations

import os
import tempfile
from enum import Enum
from pathlib import Path

SCHEMA_VERSION = "app-recovery-v3.12"

SAFE_MODE = True
HOST_DISABLED = True
DESIGN_ONLY_DISABLED = True
COLLECTION_DISABLED = True
PRODUCTION_PROMOTION_ENABLED = False
AUTO_RETRAIN_ENABLED = False
GUARDIAN_REQUIRED = True
HOST_EXECUTION_ENABLED = False
ACCOUNT_MUTATION_ENABLED = False
PRODUCTION_REMEDIATION = False

from shield_rca.v3.core.portable_paths import (
    get_default_dataset_root,
    get_default_research_root,
    resolve_default_user_data_root,
)

_MODE = os.environ.get("TRINETRA_MODE", "development").strip().lower()
_USER_ROOT = resolve_default_user_data_root(mode=_MODE if _MODE in {"development", "portable", "installed", "test", "research"} else "installed")
_DS_ROOT = get_default_dataset_root()
_TMP_ROOT = Path(os.environ.get("TRINETRA_TEMP_ROOT") or (_USER_ROOT / "temp" if _MODE in {"installed", "portable"} else Path(tempfile.gettempdir()) / "trinetra"))
_AR_DB_OVERRIDE = os.environ.get("TRINETRA_AR_DB_PATH", "").strip()
DEFAULT_DB_PATH = Path(_AR_DB_OVERRIDE) if _AR_DB_OVERRIDE else (_USER_ROOT / "databases" / "application_recovery.db" if _MODE in {"installed", "portable"} else _DS_ROOT / "12_processed" / "application_recovery" / "trinetra_ar_v3.sqlite")
DEFAULT_RESEARCH_ROOT = get_default_research_root("phase9_12")
DEFAULT_FIXTURE_ROOT = _TMP_ROOT / "ar_fixtures"


class AppRegistrationStatus(str, Enum):
    REGISTERED_FIXTURE = "REGISTERED_FIXTURE"
    AUTHORIZED_READ_ONLY = "AUTHORIZED_READ_ONLY"
    SIMULATED = "SIMULATED"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    UNSUPPORTED_PLATFORM = "UNSUPPORTED_PLATFORM"
    UNCONFIGURED = "UNCONFIGURED"
    HOST_DISABLED = "HOST_DISABLED"


class HealthState(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"
    STARTUP_FAILED = "STARTUP_FAILED"
    CONFIGURATION_INVALID = "CONFIGURATION_INVALID"
    DEPENDENCY_UNAVAILABLE = "DEPENDENCY_UNAVAILABLE"
    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    RESOURCE_PRESSURE = "RESOURCE_PRESSURE"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    UNKNOWN = "UNKNOWN"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class RecoveryOutcomeState(str, Enum):
    VERIFIED_APPLICATION_FIXTURE_RECOVERY = "VERIFIED_APPLICATION_FIXTURE_RECOVERY"
    PARTIAL_RECOVERY = "PARTIAL_RECOVERY"
    RECOVERY_FAILED = "RECOVERY_FAILED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    ROLLBACK_VERIFIED = "ROLLBACK_VERIFIED"
    ROLLBACK_FAILED = "ROLLBACK_FAILED"
    INCONCLUSIVE = "INCONCLUSIVE"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    POSTGRESQL_UNCONFIGURED = "POSTGRESQL_UNCONFIGURED"
    SIMULATED_ONLY = "SIMULATED_ONLY"
    POLICY_REJECTED = "POLICY_REJECTED"


RECOVERY_ACTIONS: tuple[str, ...] = (
    "NO_ACTION", "OBSERVE", "HUMAN_REVIEW", "VERIFY_CONFIGURATION",
    "RESTORE_FIXTURE_CONFIGURATION", "RESTART_REGISTERED_FIXTURE",
    "RESTORE_FIXTURE_DATABASE", "RESTORE_FIXTURE_BUILD",
    "ROLLBACK_FIXTURE_VERSION", "RESET_FIXTURE_CACHE",
    "SWITCH_TO_MOCK_DEPENDENCY", "VERIFY_APPLICATION",
    "VERIFY_RECOVERY", "ROLLBACK_RECOVERY",
)
