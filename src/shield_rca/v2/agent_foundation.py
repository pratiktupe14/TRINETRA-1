"""Agent Extension Architecture Registry for TRINETRA v2.0 (Phase 7.0).

Maps the 12 planned v2.0 responsibilities onto existing v1.0 CyberHeal agents
or future specialized components without creating duplicate agent classes.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class PlannedAgentRoleSpec:
    responsibility: str
    assignment_type: str  # "EXTEND_EXISTING" | "NEW_SPECIALIZED_PLANNED"
    target_component: str
    planned_phase: str
    implementation_status: str  # ALWAYS "PLANNED_NOT_OPERATIONAL" in Phase 7.0
    required_permissions: str
    action_scope: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


AGENT_EXTENSION_REGISTRY: tuple[PlannedAgentRoleSpec, ...] = (
    PlannedAgentRoleSpec("Endpoint Intelligence", "EXTEND_EXISTING", "SentinelAgent", "7.1", "PLANNED_NOT_OPERATIONAL", "READ_ONLY_OS_TELEMETRY", "OBSERVE_ONLY"),
    PlannedAgentRoleSpec("Process Analysis", "EXTEND_EXISTING", "SentinelAgent + DiagnosisAgent", "7.1", "PLANNED_NOT_OPERATIONAL", "READ_ONLY_PROCESS_META", "OBSERVE_ONLY"),
    PlannedAgentRoleSpec("File Integrity Analysis", "NEW_SPECIALIZED_PLANNED", "FileIntegrityAgent", "7.1", "PLANNED_NOT_OPERATIONAL", "READ_ONLY_FILE_HASH", "OBSERVE_ONLY"),
    PlannedAgentRoleSpec("Malware Response", "NEW_SPECIALIZED_PLANNED", "MalwareResponseAgent", "7.2", "PLANNED_NOT_OPERATIONAL", "DEFENDER_API_GATED", "QUARANTINE_APPROVAL_REQUIRED"),
    PlannedAgentRoleSpec("Network Healing", "EXTEND_EXISTING", "PlannerAgent + ExecutorAgent", "7.3", "PLANNED_NOT_OPERATIONAL", "FIREWALL_ADAPTER_GATED", "BLOCK_RATE_LIMIT_APPROVAL_REQUIRED"),
    PlannedAgentRoleSpec("Endpoint Isolation", "NEW_SPECIALIZED_PLANNED", "EndpointIsolationAgent", "7.6", "PLANNED_NOT_OPERATIONAL", "MANAGED_NIC_GATED", "ISOLATION_APPROVAL_REQUIRED"),
    PlannedAgentRoleSpec("Secure Code Analysis", "NEW_SPECIALIZED_PLANNED", "CodeSecurityAgent", "7.4", "PLANNED_NOT_OPERATIONAL", "READ_ONLY_REPO_SCAN", "OBSERVE_ONLY"),
    PlannedAgentRoleSpec("Secure Code Healing", "NEW_SPECIALIZED_PLANNED", "CodeHealingAgent", "7.4", "PLANNED_NOT_OPERATIONAL", "GIT_BRANCH_PATCH_GATED", "PATCH_REVIEW_REQUIRED"),
    PlannedAgentRoleSpec("Application Recovery", "EXTEND_EXISTING", "ExecutorAgent + VerifierAgent", "7.5", "PLANNED_NOT_OPERATIONAL", "SERVICE_RECOVERY_GATED", "RESTART_APPROVAL_REQUIRED"),
    PlannedAgentRoleSpec("OS Healing", "NEW_SPECIALIZED_PLANNED", "OSHealingAgent", "7.5", "PLANNED_NOT_OPERATIONAL", "OS_REPAIR_GATED", "REPAIR_APPROVAL_REQUIRED"),
    PlannedAgentRoleSpec("Configuration Recovery", "EXTEND_EXISTING", "ExecutorAgent + VerifierAgent", "7.5", "PLANNED_NOT_OPERATIONAL", "CONFIG_BACKUP_GATED", "ROLLBACK_APPROVAL_REQUIRED"),
    PlannedAgentRoleSpec("Backup Recovery", "NEW_SPECIALIZED_PLANNED", "BackupRecoveryAgent", "7.7", "PLANNED_NOT_OPERATIONAL", "BACKUP_RESTORE_GATED", "RESTORE_APPROVAL_REQUIRED"),
)
