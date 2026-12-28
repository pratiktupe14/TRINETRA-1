"""TRINETRA v3.0 core package."""

from shield_rca.v3.core.config import V3Config, load_v3_config
from shield_rca.v3.core.paths import V3PathManager
from shield_rca.v3.core.resources import V3ResourceManager, WORKLOAD_PROFILES
from shield_rca.v3.core.feature_flags import get_feature_flags
from shield_rca.v3.core.capabilities import build_capability_registry
from shield_rca.v3.core.health import build_foundation_health
from shield_rca.v3.core.logging_config import V3EventLogger

__all__ = [
    "V3Config",
    "load_v3_config",
    "V3PathManager",
    "V3ResourceManager",
    "WORKLOAD_PROFILES",
    "get_feature_flags",
    "build_capability_registry",
    "build_foundation_health",
    "V3EventLogger",
]
