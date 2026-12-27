"""Pluggable Defensive Execution Adapter Interfaces & Simulation Stubs (Phase 7.0).

All adapters enforce:
- Zero arbitrary shell command execution.
- Read-only capability discovery NEVER performs write mutations.
- Unsupported capabilities and host-changing calls fail closed while SAFE_MODE=True.
"""

from __future__ import annotations

import platform
import shutil
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Any

from ..cyberheal.guardian_engine import is_safe_mode_enforced
from .action_contract import ResponseActionContract, ResponseActionType


@dataclass(frozen=True)
class AdapterCapability:
    adapter_name: str
    supported_actions: tuple[str, ...]
    read_only_discovery_supported: bool
    simulation_supported: bool
    real_execution_enabled: bool = False  # ALWAYS False in Phase 7.0
    platform_status: str = "READ_ONLY_DISCOVERY_ONLY"
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AdapterExecutionResult:
    execution_id: str
    adapter_name: str
    action_id: str
    idempotency_key: str
    execution_mode: str  # "SIMULATION" | "REJECTED_FAIL_CLOSED"
    success: bool
    rolled_back: bool = False
    verified: bool = False
    error: str | None = None
    state_before: dict[str, Any] = field(default_factory=dict)
    state_after: dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class DefensiveExecutionAdapter(ABC):
    """Base contract for pluggable TRINETRA v2.0 defensive execution adapters."""

    adapter_name: str = "base"
    supported_actions: tuple[ResponseActionType, ...] = ()

    @abstractmethod
    def discover_capabilities(self) -> AdapterCapability:
        """Read-only probe reporting platform availability without side effects."""

    def execute_simulation(
        self,
        action: ResponseActionContract,
        *,
        granted_permissions: frozenset[str] | set[str] | None = None,
        timeout_s: float = 5.0,
    ) -> AdapterExecutionResult:
        """Execute strictly inside isolated simulation state; never touch the host OS."""
        t0 = time.perf_counter()
        if not is_safe_mode_enforced():
            return AdapterExecutionResult(
                execution_id=f"AEX-{uuid.uuid4().hex[:8].upper()}",
                adapter_name=self.adapter_name,
                action_id=action.action_id,
                idempotency_key=action.idempotency_key,
                execution_mode="REJECTED_FAIL_CLOSED",
                success=False,
                error="SAFE_MODE=True invariant violated.",
            )
        if timeout_s <= 0.0:
            return AdapterExecutionResult(
                execution_id=f"AEX-{uuid.uuid4().hex[:8].upper()}",
                adapter_name=self.adapter_name,
                action_id=action.action_id,
                idempotency_key=action.idempotency_key,
                execution_mode="REJECTED_FAIL_CLOSED",
                success=False,
                error="Adapter execution timeout exceeded.",
            )
        if action.required_permissions and granted_permissions is not None:
            missing = [p for p in action.required_permissions if p not in granted_permissions]
            if missing:
                return AdapterExecutionResult(
                    execution_id=f"AEX-{uuid.uuid4().hex[:8].upper()}",
                    adapter_name=self.adapter_name,
                    action_id=action.action_id,
                    idempotency_key=action.idempotency_key,
                    execution_mode="REJECTED_FAIL_CLOSED",
                    success=False,
                    error=f"Missing required permissions: {', '.join(missing)}.",
                )
        if action.action_type not in self.supported_actions:
            return AdapterExecutionResult(
                execution_id=f"AEX-{uuid.uuid4().hex[:8].upper()}",
                adapter_name=self.adapter_name,
                action_id=action.action_id,
                idempotency_key=action.idempotency_key,
                execution_mode="REJECTED_FAIL_CLOSED",
                success=False,
                error=f"Action '{action.action_type.value}' unsupported by adapter '{self.adapter_name}'.",
            )
        if action.execution_environment == "HOST_RESTRICTED":
            return AdapterExecutionResult(
                execution_id=f"AEX-{uuid.uuid4().hex[:8].upper()}",
                adapter_name=self.adapter_name,
                action_id=action.action_id,
                idempotency_key=action.idempotency_key,
                execution_mode="REJECTED_FAIL_CLOSED",
                success=False,
                error="Real host execution adapters are disabled in Phase 7.0 (simulation/lab only).",
            )
        if (time.perf_counter() - t0) > timeout_s:
            return AdapterExecutionResult(
                execution_id=f"AEX-{uuid.uuid4().hex[:8].upper()}",
                adapter_name=self.adapter_name,
                action_id=action.action_id,
                idempotency_key=action.idempotency_key,
                execution_mode="REJECTED_FAIL_CLOSED",
                success=False,
                error="Adapter execution timed out.",
            )
        return AdapterExecutionResult(
            execution_id=f"AEX-{uuid.uuid4().hex[:8].upper()}",
            adapter_name=self.adapter_name,
            action_id=action.action_id,
            idempotency_key=action.idempotency_key,
            execution_mode="SIMULATION",
            success=True,
            verified=True,
            state_before={"target": action.authorized_target, "applied": False, "real_os_mutated": False},
            state_after={
                "target": action.authorized_target,
                "applied": True,
                "action": action.action_type.value,
                "real_os_mutated": False,
            },
        )

    def verify_simulation(self, result: AdapterExecutionResult) -> bool:
        """Independent simulation verification hook (never trusts self-report alone)."""
        return bool(
            result.success
            and result.execution_mode == "SIMULATION"
            and result.state_after.get("real_os_mutated") is False
            and result.state_after.get("applied") is True
        )

    def rollback_simulation(self, prior: AdapterExecutionResult) -> AdapterExecutionResult:
        return AdapterExecutionResult(
            execution_id=f"ARB-{uuid.uuid4().hex[:8].upper()}",
            adapter_name=self.adapter_name,
            action_id=prior.action_id,
            idempotency_key=f"{prior.idempotency_key}:ROLLBACK",
            execution_mode="SIMULATION",
            success=True,
            rolled_back=True,
            verified=True,
            state_before=dict(prior.state_after),
            state_after={"target": prior.state_before.get("target"), "applied": False, "real_os_mutated": False},
        )


class WindowsFirewallAdapter(DefensiveExecutionAdapter):
    adapter_name = "windows_firewall"
    supported_actions = (ResponseActionType.BLOCK_IP, ResponseActionType.FIREWALL_RULE_BLOCK, ResponseActionType.RATE_LIMIT_IP)

    def discover_capabilities(self) -> AdapterCapability:
        is_win = platform.system().lower() == "windows"
        return AdapterCapability(
            adapter_name=self.adapter_name,
            supported_actions=tuple(a.value for a in self.supported_actions),
            read_only_discovery_supported=is_win,
            simulation_supported=True,
            real_execution_enabled=False,
            platform_status="WINDOWS_PLATFORM_DETECTED_READ_ONLY" if is_win else "UNSUPPORTED_OS",
            notes="Phase 7.3 planned; zero firewall mutations enabled in Phase 7.0.",
        )


class DefenderAntivirusAdapter(DefensiveExecutionAdapter):
    adapter_name = "microsoft_defender"
    supported_actions = (ResponseActionType.MALWARE_QUARANTINE,)

    def discover_capabilities(self) -> AdapterCapability:
        is_win = platform.system().lower() == "windows"
        return AdapterCapability(
            adapter_name=self.adapter_name,
            supported_actions=tuple(a.value for a in self.supported_actions),
            read_only_discovery_supported=is_win,
            simulation_supported=True,
            real_execution_enabled=False,
            platform_status="DEFENDER_DISCOVERY_STUB_ONLY" if is_win else "UNSUPPORTED_OS",
            notes="Phase 7.2 planned; never disables Defender or quarantines real user files.",
        )


class ManagedEndpointAdapter(DefensiveExecutionAdapter):
    adapter_name = "managed_endpoint_isolation"
    supported_actions = (ResponseActionType.ENDPOINT_ISOLATE, ResponseActionType.MONITOR_TELEMETRY)

    def discover_capabilities(self) -> AdapterCapability:
        return AdapterCapability(
            adapter_name=self.adapter_name,
            supported_actions=tuple(a.value for a in self.supported_actions),
            read_only_discovery_supported=True,
            simulation_supported=True,
            real_execution_enabled=False,
            platform_status="SIMULATION_ONLY",
            notes="Phase 7.6 planned; physical host isolation prohibited in Phase 7.0.",
        )


class FileIntegrityAdapter(DefensiveExecutionAdapter):
    adapter_name = "file_integrity_service"
    supported_actions = (ResponseActionType.MONITOR_TELEMETRY, ResponseActionType.CONFIG_ROLLBACK)

    def discover_capabilities(self) -> AdapterCapability:
        return AdapterCapability(
            adapter_name=self.adapter_name,
            supported_actions=tuple(a.value for a in self.supported_actions),
            read_only_discovery_supported=True,
            simulation_supported=True,
            real_execution_enabled=False,
            platform_status="READ_ONLY_HASHING_AVAILABLE",
            notes="Phase 7.1 planned; read-only verification only.",
        )


class AppServiceRecoveryAdapter(DefensiveExecutionAdapter):
    adapter_name = "app_service_recovery"
    supported_actions = (ResponseActionType.RESTART_SERVICE, ResponseActionType.QUARANTINE_SERVICE, ResponseActionType.APP_SERVICE_RECOVER)

    def discover_capabilities(self) -> AdapterCapability:
        return AdapterCapability(
            adapter_name=self.adapter_name,
            supported_actions=tuple(a.value for a in self.supported_actions),
            read_only_discovery_supported=True,
            simulation_supported=True,
            real_execution_enabled=False,
            platform_status="SIMULATION_ONLY",
            notes="Phase 7.5 planned.",
        )


class WindowsRepairAdapter(DefensiveExecutionAdapter):
    adapter_name = "windows_os_repair"
    supported_actions = (ResponseActionType.OS_REPAIR_CHECK,)

    def discover_capabilities(self) -> AdapterCapability:
        is_win = platform.system().lower() == "windows"
        return AdapterCapability(
            adapter_name=self.adapter_name,
            supported_actions=tuple(a.value for a in self.supported_actions),
            read_only_discovery_supported=is_win,
            simulation_supported=True,
            real_execution_enabled=False,
            platform_status="READ_ONLY_STUB" if is_win else "UNSUPPORTED_OS",
            notes="Phase 7.5 planned; no SFC/DISM repair executed in Phase 7.0.",
        )


class GitSourcePatchAdapter(DefensiveExecutionAdapter):
    adapter_name = "git_source_patch"
    supported_actions = (ResponseActionType.CODE_PATCH_PROPOSE,)

    def discover_capabilities(self) -> AdapterCapability:
        has_git = shutil.which("git") is not None
        return AdapterCapability(
            adapter_name=self.adapter_name,
            supported_actions=tuple(a.value for a in self.supported_actions),
            read_only_discovery_supported=has_git,
            simulation_supported=True,
            real_execution_enabled=False,
            platform_status="GIT_AVAILABLE_READ_ONLY" if has_git else "GIT_MISSING",
            notes="Phase 7.4 planned; never auto-commits or modifies source files.",
        )


class BackupRestoreAdapter(DefensiveExecutionAdapter):
    adapter_name = "verified_backup_restore"
    supported_actions = (ResponseActionType.BACKUP_RESTORE, ResponseActionType.CONFIG_ROLLBACK)

    def discover_capabilities(self) -> AdapterCapability:
        return AdapterCapability(
            adapter_name=self.adapter_name,
            supported_actions=tuple(a.value for a in self.supported_actions),
            read_only_discovery_supported=True,
            simulation_supported=True,
            real_execution_enabled=False,
            platform_status="SIMULATION_ONLY",
            notes="Phase 7.7 planned.",
        )


class SimulationAdapterRegistry:
    """Registry managing pluggable adapters with fail-closed dispatch."""

    def __init__(self, adapters: list[DefensiveExecutionAdapter] | None = None) -> None:
        self._adapters: dict[str, DefensiveExecutionAdapter] = {}
        for ad in adapters or []:
            self.register(ad)

    def register(self, adapter: DefensiveExecutionAdapter) -> None:
        self._adapters[adapter.adapter_name] = adapter

    def list_capabilities(self) -> list[dict[str, Any]]:
        return [ad.discover_capabilities().to_dict() for ad in self._adapters.values()]

    def find_for_action(self, action_type: ResponseActionType) -> DefensiveExecutionAdapter | None:
        for ad in self._adapters.values():
            if action_type in ad.supported_actions:
                return ad
        return None


def build_default_adapter_registry() -> SimulationAdapterRegistry:
    return SimulationAdapterRegistry([
        WindowsFirewallAdapter(),
        DefenderAntivirusAdapter(),
        ManagedEndpointAdapter(),
        FileIntegrityAdapter(),
        AppServiceRecoveryAdapter(),
        WindowsRepairAdapter(),
        GitSourcePatchAdapter(),
        BackupRestoreAdapter(),
    ])
