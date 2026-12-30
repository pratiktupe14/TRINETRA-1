"""Versioned constants, safety invariants & enums for Phase 9.18.2 + 9.19A-9.19D."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

SCHEMA_VERSION = "validation-lab-v3.19"

# Non-negotiable safety invariants
SAFE_MODE = True
HOST_DISABLED = True
DESIGN_ONLY_DISABLED = True
COLLECTION_DISABLED = True
ACCOUNT_MUTATION_ENABLED = False
PRODUCTION_PATCHING_DISABLED = True
PRODUCTION_PROMOTION_ENABLED = False
AUTO_RETRAIN_ENABLED = False
GUEST_EXECUTION_ENABLED = False  # Requires separate explicit operator approval + lab provider

# Paths
REPO_ROOT = Path(r"D:\TRINETRA\TRINETRA-main")
DATASET_ROOT = Path(r"D:\TRINETRA\dataset")
PROCESSED_ROOT = DATASET_ROOT / "12_processed"
LAB_DB_PATH = PROCESSED_ROOT / "validation_lab" / "trinetra_lab_v3.sqlite"
P919_RESEARCH_ROOT = Path(r"D:\TRINETRA\research\v3\phase9_19")
P919_DATASETS_DIR = P919_RESEARCH_ROOT / "datasets"
P9182_RESEARCH_ROOT = Path(r"D:\TRINETRA\research\v3\phase9_18_2")
P9181_ROOT = Path(r"D:\TRINETRA\research\v3\phase9_18_1")
PROTECTED_MANIFEST_PATH = REPO_ROOT / "docs" / "TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json"

# Protected path prefixes strictly denied from fixture operations
FORBIDDEN_PATH_PREFIXES: tuple[str, ...] = (
    "c:\\windows",
    "c:\\program files",
    "c:\\users",
    "d:\\trinetra\\dataset\\01_",
    "d:\\trinetra\\dataset\\02_",
    "d:\\trinetra\\dataset\\03_",
    "d:\\trinetra\\dataset\\04_",
    "d:\\trinetra\\dataset\\05_",
    "d:\\trinetra\\dataset\\06_",
    "d:\\trinetra\\dataset\\07_",
    "d:\\trinetra\\trinetra-main\\artifacts\\world_model",
    "d:\\trinetra\\trinetra-main\\artifacts\\incidents\\cyberheal.db",
)


class EvidenceClass(str, Enum):
    SYNTHETIC_SIMULATED = "SYNTHETIC_SIMULATED"
    CONTROLLED_FIXTURE = "CONTROLLED_FIXTURE"
    ISOLATED_GUEST_FIXTURE = "ISOLATED_GUEST_FIXTURE"
    ISOLATED_GUEST_VERIFIED = "ISOLATED_GUEST_VERIFIED"
    HUMAN_REVIEWED = "HUMAN_REVIEWED"
    AUTHORIZED_OPERATIONAL = "AUTHORIZED_OPERATIONAL"
    UNKNOWN = "UNKNOWN"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ReadinessState(str, Enum):
    READ_ONLY_AUDIT_READY = "READ_ONLY_AUDIT_READY"
    FIXTURE_READY = "FIXTURE_READY"
    SIMULATION_READY = "SIMULATION_READY"
    VM_PROVIDER_UNAVAILABLE = "VM_PROVIDER_UNAVAILABLE"
    VIRTUALIZATION_DISABLED = "VIRTUALIZATION_DISABLED"
    INSUFFICIENT_MEMORY = "INSUFFICIENT_MEMORY"
    INSUFFICIENT_STORAGE = "INSUFFICIENT_STORAGE"
    GUEST_IMAGE_MISSING = "GUEST_IMAGE_MISSING"
    OPERATOR_APPROVAL_REQUIRED = "OPERATOR_APPROVAL_REQUIRED"
    GUEST_VALIDATION_READY = "GUEST_VALIDATION_READY"
    BLOCKED_BY_POLICY = "BLOCKED_BY_POLICY"


class VerificationStatus(str, Enum):
    VERIFIED_FIXTURE_RECOVERY = "VERIFIED_FIXTURE_RECOVERY"
    VERIFIED_GUEST_RECOVERY = "VERIFIED_GUEST_RECOVERY"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    PARTIAL_RECOVERY = "PARTIAL_RECOVERY"
    ROLLBACK_REQUIRED = "ROLLBACK_REQUIRED"
    ROLLBACK_VERIFIED = "ROLLBACK_VERIFIED"
    ROLLBACK_FAILED = "ROLLBACK_FAILED"
    INCONCLUSIVE = "INCONCLUSIVE"
    BLOCKED_RESOURCE = "BLOCKED_RESOURCE"
    BLOCKED_AUTHORIZATION = "BLOCKED_AUTHORIZATION"
