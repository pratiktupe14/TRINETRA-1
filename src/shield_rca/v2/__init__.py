"""TRINETRA v2.0 Phase 7.0 Foundation Package.

Provides versioned endpoint state schemas, typed defensive response action
contracts, fail-closed execution adapter interfaces, Guardian v2.0 policy
governance with emergency-stop latches, and agent extension descriptors.

Strict Phase 7.0 invariant: SAFE_MODE=True; zero real host mutations.
"""

from .action_contract import (
    ActionLifecycleState,
    RiskClassification,
    ResponseActionContract,
    ResponseActionType,
    VALID_ACTION_TRANSITIONS,
    compute_action_hash,
    validate_transition,
)
from .agent_foundation import AGENT_EXTENSION_REGISTRY, PlannedAgentRoleSpec
from .endpoint_schema import (
    ENDPOINT_SCHEMA_VERSION,
    EndpointStateRecord,
    export_endpoint_state_json_schema,
)
from .execution_adapters import (
    AdapterCapability,
    AdapterExecutionResult,
    DefensiveExecutionAdapter,
    SimulationAdapterRegistry,
    build_default_adapter_registry,
)
from .guardian_v2 import (
    ExecutionMode,
    GUARDIAN_V2_POLICY_VERSION,
    GuardianV2Decision,
    GuardianV2PolicyEngine,
)

__all__ = [
    "AGENT_EXTENSION_REGISTRY",
    "ActionLifecycleState",
    "AdapterCapability",
    "AdapterExecutionResult",
    "DefensiveExecutionAdapter",
    "ENDPOINT_SCHEMA_VERSION",
    "EndpointStateRecord",
    "ExecutionMode",
    "GUARDIAN_V2_POLICY_VERSION",
    "GuardianV2Decision",
    "GuardianV2PolicyEngine",
    "PlannedAgentRoleSpec",
    "ResponseActionContract",
    "ResponseActionType",
    "RiskClassification",
    "SimulationAdapterRegistry",
    "VALID_ACTION_TRANSITIONS",
    "build_default_adapter_registry",
    "compute_action_hash",
    "export_endpoint_state_json_schema",
    "validate_transition",
]
