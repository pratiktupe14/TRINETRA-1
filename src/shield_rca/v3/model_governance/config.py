"""Versioned constants, lifecycle enums, feature contracts & safety invariants (Phase 9.18)."""

from __future__ import annotations

from enum import Enum
import os
from pathlib import Path

SCHEMA_VERSION = "mlg-v3.18"

# Non-negotiable preservation invariants
SAFE_MODE = True
HOST_DISABLED = True
DESIGN_ONLY_DISABLED = True
COLLECTION_DISABLED = True
ACCOUNT_MUTATION_ENABLED = False
PRODUCTION_PATCHING_DISABLED = True
PRODUCTION_PROMOTION_ENABLED = False
AUTO_RETRAIN_ENABLED = False
RESEARCH_IMPROVEMENT_TARGET_PCT = 20.0

# Resource governance gates (never lowered)
MIN_C_FREE_GB_FOR_GPU_TRAINING = 15.0
MIN_RAM_FREE_GB_FOR_GPU_TRAINING = 4.0
MIN_RAM_FREE_GB_FOR_CPU_RESEARCH = 1.0

# Portable paths (honor env overrides; fallback to repo-relative / %LOCALAPPDATA%\TRINETRA when D: absent)
REPO_ROOT = Path(os.environ.get("TRINETRA_HOME") or Path(__file__).resolve().parents[4])
_DEV_DS = Path(r"D:\TRINETRA\dataset")
_DATA_FALLBACK = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "TRINETRA"
DATASET_ROOT = Path(os.environ.get("TRINETRA_DATASET_ROOT") or (_DEV_DS if _DEV_DS.exists() else _DATA_FALLBACK / "datasets"))
PROCESSED_ROOT = DATASET_ROOT / "12_processed"
MLG_DB_PATH = PROCESSED_ROOT / "model_governance" / "trinetra_mlg_v3.sqlite"
MLG_PARQUET_DIR = PROCESSED_ROOT / "model_governance" / "parquet"
_DEV_RES = Path(r"D:\TRINETRA\research\v3")
_RES_ROOT = Path(os.environ.get("TRINETRA_RESEARCH_ROOT") or (_DEV_RES if _DEV_RES.exists() else _DATA_FALLBACK / "research"))
MLG_RESEARCH_ROOT = _RES_ROOT / "phase9_18"
PROTECTED_MANIFEST_PATH = REPO_ROOT / "docs" / "TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json"
UPI_DB_PATH = PROCESSED_ROOT / "unified_predictive_intelligence" / "trinetra_upi_v3.sqlite"
P99_ROOT = _RES_ROOT / "phase9_9"
from shield_rca.v3.core.portable_paths import get_default_research_root
P97_ROOT = get_default_research_root("phase9_7")
P971_ROOT = get_default_research_root("phase9_7_1")

# Distinct feature domain contracts (zero-padding strictly forbidden)
FEATURE_CONTRACTS: dict[str, dict[str, object]] = {
    "network_state_280d": {
        "dim": 280,
        "dtype": "float32",
        "domain": "CIC-IDS2017 / CSE-CIC-IDS2018",
        "missing_policy": "EXPLICIT_REJECT_OR_TRAIN_MEDIAN",
        "unit": "mixed_normalized_and_raw",
    },
    "ctu13_state_65d": {
        "dim": 65,
        "dtype": "float32",
        "domain": "CTU-13 NetFlow",
        "missing_policy": "EXPLICIT_REJECT_OR_TRAIN_MEDIAN",
        "unit": "mixed_flow_aggregates",
    },
    "legacy_feature_31d": {
        "dim": 31,
        "dtype": "float32",
        "domain": "Legacy Flow Domain",
        "missing_policy": "EXPLICIT_REJECT",
        "unit": "legacy_summary",
    },
    "flow_features_78d": {
        "dim": 78,
        "dtype": "float32",
        "domain": "CICFlowMeter Flow Vector",
        "missing_policy": "EXPLICIT_REJECT_OR_FLAG",
        "unit": "flow_statistics",
    },
    "packet_features_18d": {
        "dim": 18,
        "dtype": "float32",
        "domain": "Packet Header Summary",
        "missing_policy": "EXPLICIT_REJECT",
        "unit": "packet_header_metrics",
    },
}


class ModelLifecycle(str, Enum):
    DISCOVERED = "DISCOVERED"
    REGISTERED = "REGISTERED"
    VALIDATED = "VALIDATED"
    EXPERIMENTAL = "EXPERIMENTAL"
    CANDIDATE = "CANDIDATE"
    CHALLENGER = "CHALLENGER"
    RESEARCH_CHAMPION = "RESEARCH_CHAMPION"
    SHADOW_EVALUATED = "SHADOW_EVALUATED"
    REJECTED = "REJECTED"
    ARCHIVED = "ARCHIVED"
    BLOCKED = "BLOCKED"
    PRODUCTION_PROTECTED = "PRODUCTION_PROTECTED"


class DataQualityStatus(str, Enum):
    PASS = "PASS"
    WARNING = "WARNING"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    REJECTED = "REJECTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class DriftType(str, Enum):
    NO_SIGNIFICANT_DRIFT = "NO_SIGNIFICANT_DRIFT"
    DATA_DRIFT = "DATA_DRIFT"
    PREDICTION_DRIFT = "PREDICTION_DRIFT"
    PERFORMANCE_DRIFT = "PERFORMANCE_DRIFT"
    POSSIBLE_CONCEPT_DRIFT = "POSSIBLE_CONCEPT_DRIFT"
    INSUFFICIENT_GROUND_TRUTH = "INSUFFICIENT_GROUND_TRUTH"


class OodStatus(str, Enum):
    IN_DISTRIBUTION = "IN_DISTRIBUTION"
    POSSIBLE_SHIFT = "POSSIBLE_SHIFT"
    OUT_OF_DISTRIBUTION = "OUT_OF_DISTRIBUTION"
    INCOMPATIBLE_FEATURE_SPACE = "INCOMPATIBLE_FEATURE_SPACE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class PromotionState(str, Enum):
    DRAFT = "DRAFT"
    EVALUATED = "EVALUATED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    APPROVED_FOR_RESEARCH = "APPROVED_FOR_RESEARCH"
    RESEARCH_CHAMPION = "RESEARCH_CHAMPION"
    REJECTED = "REJECTED"
    ROLLED_BACK = "ROLLED_BACK"
    ARCHIVED = "ARCHIVED"


class EvidenceClass(str, Enum):
    OBSERVED = "OBSERVED"
    HUMAN_REVIEWED = "HUMAN_REVIEWED"
    VERIFIED_FIXTURE = "VERIFIED_FIXTURE"
    SIMULATED = "SIMULATED"
    PREDICTED = "PREDICTED"
    CONTROLLED_FIXTURE = "CONTROLLED_FIXTURE"
    POLICY_REJECTION = "POLICY_REJECTION"
    BLOCKED_RESOURCE = "BLOCKED_RESOURCE"
    UNSUPPORTED_CAPABILITY = "UNSUPPORTED_CAPABILITY"
    UNKNOWN = "UNKNOWN"
