"""Safe immutable defaults for TRINETRA v3.0 Phase 9.6 Identity Intelligence."""

from __future__ import annotations

SAFE_MODE = True
HOST_DISABLED = True
DESIGN_ONLY_DISABLED = True
COLLECTION_DEFAULT_STATE = "COLLECTION_DISABLED"
ACCOUNT_MUTATION_ENABLED = False
GUARDIAN_REQUIRED = True
MAX_STREAM_LINES_DEFAULT = 10_000
MAX_STREAM_LINES_HARD = 100_000
DEFAULT_DATASET_ROOT = r"D:\TRINETRA\dataset"
DEFAULT_DB_SUBPATH = r"12_processed\identity_intelligence\trinetra_identity_v3.sqlite"
DEFAULT_TMP_ROOT = r"D:\TRINETRA\tmp\identity_intelligence"
