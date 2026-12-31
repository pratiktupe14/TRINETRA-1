"""Versioned constants, approved paths & immutable safety invariants for TRINETRA v3.0 Phase 9.9F."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

SCHEMA_VERSION = "acwm-v3.9f"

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

_DEV_DS = Path(r"D:\TRINETRA\dataset")
_DATA_FALLBACK = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "TRINETRA"
_DS_ROOT = Path(os.environ.get("TRINETRA_DATASET_ROOT") or (_DEV_DS if _DEV_DS.exists() else _DATA_FALLBACK / "datasets"))
_DEV_TMP = Path(r"D:\TRINETRA\tmp")
_TMP_ROOT = Path(os.environ.get("TRINETRA_TEMP_ROOT") or (_DEV_TMP if _DEV_TMP.exists() else Path(tempfile.gettempdir()) / "trinetra"))
_DEV_RES = Path(r"D:\TRINETRA\research\v3")
DEFAULT_INTERVENTION_ROOT = _DS_ROOT / "08_defensive_intervention"
DEFAULT_OUTCOME_ROOT = _DS_ROOT / "09_recovery_outcome"
DEFAULT_PROCESSED_ROOT = _DS_ROOT / "12_processed" / "action_conditioned_world_model"
DEFAULT_FIXTURE_TEMP_ROOT = _TMP_ROOT / "acwm_fixtures"
DEFAULT_RESEARCH_ROOT = Path(os.environ.get("TRINETRA_RESEARCH_ROOT") or (_DEV_RES if _DEV_RES.exists() else _DATA_FALLBACK / "research")) / "phase9_9" / "phase9_9F"

INTERVENTION_SUBDIRS = (
    "schemas", "synthetic", "controlled_fixtures", "paired_interventions",
    "no_action_controls", "manifests", "validation", "quarantine",
)
OUTCOME_SUBDIRS = (
    "schemas", "synthetic", "controlled_fixtures", "verified_fixture_outcomes",
    "failed_recoveries", "rollback_outcomes", "partial_recoveries", "manifests", "validation",
)

STATE_FEATURES: tuple[str, ...] = (
    "health", "availability", "config_integrity", "data_integrity",
    "cache_consistency", "dependency_health", "queue_load", "resource_pressure",
    "anomaly_score", "threat_risk", "backup_verified", "contained",
    "identity_review_pending", "version_healthy", "error_rate",
)
STATE_DIM = len(STATE_FEATURES)

SEEDS: tuple[int, ...] = (42, 101, 202)
