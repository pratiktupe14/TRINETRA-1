"""TRINETRA v2.0 Phase 7.5 — OS Intelligence, Application Recovery & System Self-Healing."""

from .diagnostics import (
    analyze_service_failures,
    assess_config_drift,
    canonical_config_hash,
    collect_system_health_observation,
    deterministic_root_cause_analysis,
    diagnose_app_dependencies,
    discover_diagnostic_providers,
)
from .fixture_recovery import OSRepairAdapterRegistry, OwnedTestFixture
from .guardian_recovery import GuardianSystemRepairPolicy, SystemGuardianDecision
from .models import (
    PROTECTED_WINDOWS_SERVICES,
    AppHealthState,
    AuthorizedApplication,
    CapabilityState,
    DiagnosticProviderRecord,
    RecoveryCategory,
    RecoveryProposal,
    RootCauseRecord,
    ServiceFailureClass,
    SystemHealthObservation,
    VerificationStatus,
    compute_recovery_plan_hash,
    export_system_health_schema,
)
from .service import SystemRecoveryService, get_system_recovery_service
from .store import SystemRecoveryStore

__all__ = [
    "AppHealthState",
    "AuthorizedApplication",
    "CapabilityState",
    "DiagnosticProviderRecord",
    "GuardianSystemRepairPolicy",
    "OSRepairAdapterRegistry",
    "OwnedTestFixture",
    "PROTECTED_WINDOWS_SERVICES",
    "RecoveryCategory",
    "RecoveryProposal",
    "RootCauseRecord",
    "ServiceFailureClass",
    "SystemGuardianDecision",
    "SystemHealthObservation",
    "SystemRecoveryService",
    "SystemRecoveryStore",
    "VerificationStatus",
    "analyze_service_failures",
    "assess_config_drift",
    "canonical_config_hash",
    "collect_system_health_observation",
    "compute_recovery_plan_hash",
    "deterministic_root_cause_analysis",
    "diagnose_app_dependencies",
    "discover_diagnostic_providers",
    "export_system_health_schema",
    "get_system_recovery_service",
]
