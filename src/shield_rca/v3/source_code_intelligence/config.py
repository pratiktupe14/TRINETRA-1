"""Configuration, enums, and immutable safety invariants for Phase 9.14."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

SCHEMA_VERSION = "sci-v3.14"

DEFAULT_SCI_DATA_ROOT = Path(r"D:\TRINETRA\dataset\12_processed\source_code_intelligence")
DEFAULT_SCI_DB_PATH = DEFAULT_SCI_DATA_ROOT / "trinetra_sci_v3.sqlite"
SCI_RESEARCH_ROOT = Path(r"D:\TRINETRA\research\v3\phase9_14")
DATASET_ROOT = Path(r"D:\TRINETRA\dataset")
TRINETRA_REPO_ROOT = Path(r"D:\TRINETRA\TRINETRA-main")

# Immutable safety flags
SAFE_MODE = True
HOST_DISABLED = True
PRODUCTION_PATCHING_DISABLED = True
GUARDIAN_REQUIRED = True
DESIGN_ONLY_DISABLED = True
COLLECTION_DISABLED = True
PRODUCTION_PROMOTION_ENABLED = False
AUTO_RETRAIN_ENABLED = False
EXTERNAL_AI_CODE_UPLOAD_DISABLED = True

PROTECTED_FILENAMES = frozenset({
    "cyberheal.db",
    "best_model.pt",
    ".env",
    ".trinetra_operator_token",
    "id_rsa",
})


class LanguageId(str, Enum):
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    JAVA = "java"
    C = "c"
    CPP = "cpp"


class RepairState(str, Enum):
    PROPOSED = "PROPOSED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    APPLIED_UNVERIFIED = "APPLIED_UNVERIFIED"
    VERIFIED_REPAIR = "VERIFIED_REPAIR"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    ROLLED_BACK = "ROLLED_BACK"
    BLOCKED = "BLOCKED"
    ESCALATED = "ESCALATED"


class EvidenceType(str, Enum):
    READ_ONLY_METADATA = "READ_ONLY_METADATA"
    CONTROLLED_FIXTURE = "CONTROLLED_FIXTURE"
    POLICY_REJECTION = "POLICY_REJECTION"
    SIMULATED = "SIMULATED"
    UNAVAILABLE = "UNAVAILABLE"
