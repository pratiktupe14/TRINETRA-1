"""Configuration, enums, and immutable safety invariants for Phase 9.17 Digital Twin."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

SCHEMA_VERSION = "udt-v3.17"

from shield_rca.v3.core.portable_paths import get_default_dataset_root, get_default_research_root
DEFAULT_UDT_DATA_ROOT = get_default_dataset_root() / "12_processed" / "digital_twin"
DEFAULT_UDT_DB_PATH = DEFAULT_UDT_DATA_ROOT / "trinetra_udt_v3.sqlite"
UDT_RESEARCH_ROOT = get_default_research_root("phase9_17")

# Immutable safety invariants
SAFE_MODE = True
HOST_DISABLED = True
DESIGN_ONLY_DISABLED = True
COLLECTION_DISABLED = True
ACCOUNT_MUTATION_ENABLED = False
PRODUCTION_PATCHING_DISABLED = True
PRODUCTION_PROMOTION_ENABLED = False
AUTO_RETRAIN_ENABLED = False
GUARDIAN_REQUIRED = True
OFFENSIVE_ROUTE_DISCOVERY_DISABLED = True

# Feature space contracts from Phase 9.9 (zero-padding strictly forbidden!)
SUPPORTED_FEATURE_CONTRACTS = {
    "network_state_280d": 280,
    "ctu13_native_65d": 65,
    "legacy_domain_31d": 31,
    "flow_features_78d": 78,
    "packet_features_18d": 18,
}


class EvidenceClass(str, Enum):
    OBSERVED = "OBSERVED"
    DERIVED = "DERIVED"
    INFERRED = "INFERRED"
    PREDICTED = "PREDICTED"
    SIMULATED = "SIMULATED"
    HUMAN_REVIEWED = "HUMAN_REVIEWED"
    UNKNOWN = "UNKNOWN"


class EntityCategory(str, Enum):
    ENDPOINT = "ENDPOINT"
    SERVER = "SERVER"
    VIRTUAL_MACHINE = "VIRTUAL_MACHINE"
    NETWORK_SEGMENT = "NETWORK_SEGMENT"
    NETWORK_DEVICE = "NETWORK_DEVICE"
    APPLICATION = "APPLICATION"
    SERVICE = "SERVICE"
    DATABASE = "DATABASE"
    FIM_OBJECT = "FIM_OBJECT"
    SOFTWARE_PACKAGE = "SOFTWARE_PACKAGE"
    IDENTITY = "IDENTITY"
    ROLE = "ROLE"
    GROUP = "GROUP"
    SERVICE_ACCOUNT = "SERVICE_ACCOUNT"
    INCIDENT = "INCIDENT"
    ALERT = "ALERT"
    SECURITY_PROVIDER = "SECURITY_PROVIDER"
    BACKUP = "BACKUP"
    RECOVERY_POINT = "RECOVERY_POINT"
    RECOVERY_PLAN = "RECOVERY_PLAN"
    PREDICTION = "PREDICTION"
    BUSINESS_SERVICE = "BUSINESS_SERVICE"


class RelationshipType(str, Enum):
    DEPENDS_ON = "DEPENDS_ON"
    HOSTED_ON = "HOSTED_ON"
    CONNECTED_TO = "CONNECTED_TO"
    USES_SERVICE = "USES_SERVICE"
    BELONGS_TO = "BELONGS_TO"
    AUTHORIZED_FOR = "AUTHORIZED_FOR"
    PROTECTED_BY = "PROTECTED_BY"
    BACKED_UP_BY = "BACKED_UP_BY"
    RESTORED_FROM = "RESTORED_FROM"
    OBSERVED_BY = "OBSERVED_BY"
    RELATED_TO_INCIDENT = "RELATED_TO_INCIDENT"
    HAS_FINDING = "HAS_FINDING"
    HAS_RECOVERY_PLAN = "HAS_RECOVERY_PLAN"
