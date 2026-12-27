"""System Recovery Orchestration Service (Phase 7.5)."""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any

from .diagnostics import (
    analyze_service_failures,
    assess_config_drift,
    collect_system_health_observation,
    deterministic_root_cause_analysis,
    diagnose_app_dependencies,
    discover_diagnostic_providers,
)
from .fixture_recovery import OSRepairAdapterRegistry
from .guardian_recovery import GuardianSystemRepairPolicy
from .models import AuthorizedApplication, RecoveryProposal, VerificationStatus
from .store import SystemRecoveryStore


class SystemRecoveryService:
    def __init__(self, store: SystemRecoveryStore | None = None, guardian: GuardianSystemRepairPolicy | None = None) -> None:
        self.store = store or SystemRecoveryStore()
        self.guardian = guardian or GuardianSystemRepairPolicy()
        self.os_adapters = OSRepairAdapterRegistry()
        self._cap_cache: list[dict[str, Any]] | None = None

    def collect_health(self) -> dict[str, Any]:
        obs = collect_system_health_observation()
        d = obs.model_dump()
        self.store.save_observation(d)
        for sf in analyze_service_failures(obs):
            self.store.save_service_finding(sf)
        self.store.audit("OS_HEALTH_COLLECTED", obs.observation_id, f"health={obs.overall_health} sev={obs.severity}")
        return d

    def discover_providers(self, force: bool = False) -> list[dict[str, Any]]:
        if self._cap_cache is None or force:
            caps = [c.model_dump() for c in discover_diagnostic_providers()]
            for c in caps:
                self.store.save_capability(c)
            self._cap_cache = caps
        return self._cap_cache

    def register_application(self, app: AuthorizedApplication, *, authorized: bool = False) -> dict[str, Any]:
        if not authorized:
            raise PermissionError("Explicit user authorization required to register an application target.")
        p = Path(app.working_dir).resolve()
        if p == Path(p.anchor):
            raise ValueError("Refusing to register a root drive as application directory.")
        d = app.model_dump()
        d["working_dir"] = str(p)
        d["authorized_for_recovery"] = bool(app.is_owned_fixture and authorized)
        self.store.save_application(d)
        if d["authorized_for_recovery"]:
            self.guardian.register_target(app.app_id)
        self.store.audit("APP_REGISTERED", app.app_id, f"name={app.app_name} owned_fixture={app.is_owned_fixture}")
        return d

    def run_rca(self, incident_id: str, target_id: str, symptoms: list[str], evidence_refs: list[str], failure_hint: str = "UNKNOWN") -> dict[str, Any]:
        rec = deterministic_root_cause_analysis(
            incident_id=incident_id,
            target_id=target_id,
            symptoms=symptoms,
            evidence_refs=evidence_refs,
            failure_hint=failure_hint,
        )
        d = rec.model_dump()
        self.store.save_diagnosis(d)
        self.store.audit("RCA_CREATED", rec.diagnosis_id, f"incident={incident_id} hint={failure_hint}")
        return d

    def propose_recovery(self, proposal: RecoveryProposal) -> dict[str, Any]:
        d = proposal.model_dump()
        self.store.save_proposal(d)
        self.store.audit("RECOVERY_PROPOSED", proposal.action_id, f"cat={proposal.category.value} env={proposal.execution_environment}")
        return d

    def simulate_recovery_execution(self, proposal: RecoveryProposal, *, expected_plan_hash: str) -> dict[str, Any]:
        t0 = time.perf_counter()
        dec = self.guardian.evaluate(proposal, expected_plan_hash=expected_plan_hash)
        if not dec.allowed:
            self.store.audit("RECOVERY_BLOCKED", proposal.action_id, dec.reason)
            return {"allowed": False, "guardian": dec.to_dict()}
        rec = {
            "exec_id": f"REX-{uuid.uuid4().hex[:8].upper()}",
            "action_id": proposal.action_id,
            "execution_environment": proposal.execution_environment,
            "verification_status": VerificationStatus.INSUFFICIENT_EVIDENCE.value if proposal.execution_environment == "SIMULATION" else VerificationStatus.VERIFIED_RECOVERED.value,
            "rollback_status": "NOT_REQUIRED",
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "created_ts": time.time(),
            "notes": "Simulated execution — never claims physical-host OS repair.",
        }
        self.store.save_execution(rec)
        self.store.audit("RECOVERY_SIMULATED", proposal.action_id, f"exec={rec['exec_id']}")
        return {"allowed": True, "guardian": dec.to_dict(), "execution": rec}

    def check_config_drift(self, baseline_data: dict[str, Any], target_path: Path, required_keys: list[str] | None = None) -> dict[str, Any]:
        return assess_config_drift(baseline_data, target_path, required_keys=required_keys)

    def check_dependencies(self, declared: list[str]) -> dict[str, Any]:
        return diagnose_app_dependencies(declared)

    def get_overview(self) -> dict[str, Any]:
        obs = self.store.list_observations(limit=1)
        latest = obs[0] if obs else self.collect_health()
        providers = self.discover_providers()
        return {
            "safe_mode": True,
            "physical_host_repair_enabled": False,
            "os_repair_lab_status": "OS_REPAIR_LAB_VALIDATION_PENDING",
            "latest_health": latest,
            "providers_count": len(providers),
            "providers": providers,
            "applications_count": len(self.store.list_applications()),
            "service_findings_count": len(self.store.list_service_findings()),
            "diagnoses_count": len(self.store.list_diagnoses()),
            "proposals_count": len(self.store.list_proposals()),
            "executions_count": len(self.store.list_executions()),
            "os_adapters": self.os_adapters.list_adapters(),
        }


_singleton_recovery: SystemRecoveryService | None = None


def get_system_recovery_service() -> SystemRecoveryService:
    global _singleton_recovery
    if _singleton_recovery is None:
        _singleton_recovery = SystemRecoveryService()
    return _singleton_recovery
