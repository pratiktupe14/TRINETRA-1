"""Versioned constants & safety invariants for Phase 9.9B/9.9C."""

from __future__ import annotations

SCHEMA_VERSION = "predictive-wm-v3.0"
from shield_rca.v3.core.portable_paths import get_default_research_root
DEFAULT_MATERIALIZED_ROOT = str(get_default_research_root("phase6_2_materialized"))
DEFAULT_RESEARCH_ROOT = str(get_default_research_root("phase9_9"))

SAFE_MODE = True
HOST_DISABLED = True
DESIGN_ONLY_DISABLED = True
COLLECTION_DISABLED = True
PRODUCTION_PROMOTION_ENABLED = False
GPU_TRAINING_ACTIVATED = False

SUPPORTED_CONTEXTS: tuple[int, ...] = (8, 16, 32, 64)
SUPPORTED_HORIZONS: tuple[int, ...] = (1, 3, 5, 10)
ALLOWED_DATASET_IDS: frozenset[str] = frozenset({
    "stage_a_cic2017_280d",
    "stage_b_cse2018_30sbins_280d",
    "stage_c_ctu13_65d",
})
