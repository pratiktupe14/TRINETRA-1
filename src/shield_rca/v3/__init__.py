"""TRINETRA v3.0 Core Architecture & Runtime Foundation (Phase 9.0B).

Importing this package performs NO side effects: no database creation, no
dataset scanning, no background threads, no CUDA initialization, and no
network capture.
"""

from shield_rca.v3.core.version import (
    CONFIG_SCHEMA_VERSION,
    CONTRACT_SCHEMA_VERSION,
    TRINETRA_V3_PHASE,
    TRINETRA_V3_VERSION,
)

__all__ = [
    "TRINETRA_V3_VERSION",
    "TRINETRA_V3_PHASE",
    "CONFIG_SCHEMA_VERSION",
    "CONTRACT_SCHEMA_VERSION",
]
