"""TRINETRA v2.0 Phase 7.4 — Code Security, Vulnerability Detection & Secure Code Healing."""

from .guardian_code import GuardianCodePolicy
from .models import (
    DependencyComponent,
    FindingStatus,
    PatchProposal,
    RepairLifecycleState,
    RepositoryRecord,
    SecretFinding,
    VulnerabilityFinding,
    export_vulnerability_schema,
)
from .repair import apply_patch_in_isolated_git, diagnose_finding, generate_deterministic_patch, rollback_isolated_repair
from .scanners import (
    discover_scanner_capabilities,
    generate_cyclonedx_sbom,
    parse_dependencies,
    scan_repository_sast,
    scan_repository_secrets,
)
from .service import CodeSecurityService, get_code_security_service
from .store import CodeSecurityStore

__all__ = [
    "CodeSecurityService",
    "CodeSecurityStore",
    "DependencyComponent",
    "FindingStatus",
    "GuardianCodePolicy",
    "PatchProposal",
    "RepairLifecycleState",
    "RepositoryRecord",
    "SecretFinding",
    "VulnerabilityFinding",
    "apply_patch_in_isolated_git",
    "diagnose_finding",
    "discover_scanner_capabilities",
    "export_vulnerability_schema",
    "generate_cyclonedx_sbom",
    "generate_deterministic_patch",
    "get_code_security_service",
    "parse_dependencies",
    "rollback_isolated_repair",
    "scan_repository_sast",
    "scan_repository_secrets",
]
