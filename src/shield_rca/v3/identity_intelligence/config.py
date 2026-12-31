"""Safe immutable defaults for TRINETRA v3.0 Phase 9.6 Identity Intelligence."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

SAFE_MODE = True
HOST_DISABLED = True
DESIGN_ONLY_DISABLED = True
COLLECTION_DEFAULT_STATE = "COLLECTION_DISABLED"
ACCOUNT_MUTATION_ENABLED = False
GUARDIAN_REQUIRED = True
MAX_STREAM_LINES_DEFAULT = 10_000
MAX_STREAM_LINES_HARD = 100_000
_DEV_DS = Path(r"D:\TRINETRA\dataset")
_DATA_FALLBACK = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "TRINETRA"
DEFAULT_DATASET_ROOT = str(Path(os.environ.get("TRINETRA_DATASET_ROOT") or (_DEV_DS if _DEV_DS.exists() else _DATA_FALLBACK / "datasets")))
DEFAULT_DB_SUBPATH = r"12_processed\identity_intelligence\trinetra_identity_v3.sqlite"
_DEV_TMP = Path(r"D:\TRINETRA\tmp")
DEFAULT_TMP_ROOT = str(Path(os.environ.get("TRINETRA_TEMP_ROOT") or (_DEV_TMP if _DEV_TMP.exists() else Path(tempfile.gettempdir()) / "trinetra")) / "identity_intelligence")
