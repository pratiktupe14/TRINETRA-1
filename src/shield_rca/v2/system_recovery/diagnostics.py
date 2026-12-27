"""Read-Only Windows OS Diagnostics, Config Drift, Service Intelligence & RCA (Phase 7.5)."""

from __future__ import annotations

import configparser
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import time
import tomllib
import uuid
from pathlib import Path
from typing import Any

import psutil

from ..endpoint.collectors import (
    collect_os_info,
    collect_resources,
    collect_security_events,
    collect_services,
    evaluate_system_health,
)
from .models import (
    CapabilityState,
    DiagnosticProviderRecord,
    RecoveryCategory,
    RootCauseRecord,
    ServiceFailureClass,
    SystemHealthObservation,
)

SENSITIVE_CONFIG_KEYS = ("password", "passwd", "secret", "token", "api_key", "apikey", "credential", "private_key")


def _check_pending_restart_readonly() -> bool | None:
    if os.name != "nt":
        return None
    try:
        import winreg  # type: ignore

        keys = (
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired"),
        )
        for hive, subkey in keys:
            try:
                with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ):
                    return True
            except FileNotFoundError:
                continue
        return False
    except Exception:
        return None


def collect_system_health_observation() -> SystemHealthObservation:
    """Extend Phase 7.1 read-only collectors without modifying the host OS."""
    t0 = time.time()
    os_env = collect_os_info()
    res_env = collect_resources()
    svc_env = collect_services()
    evt_env = collect_security_events()
    os_data = os_env.data if isinstance(os_env.data, dict) else (getattr(os_env.data, "model_dump", lambda: {})() if os_env.data else {})
    res_data = res_env.data if isinstance(res_env.data, dict) else (getattr(res_env.data, "model_dump", lambda: {})() if res_env.data else {})
    eval_res = evaluate_system_health(res_data) if res_data else {}
    svc_list = svc_env.data if isinstance(svc_env.data, list) else []
    evt_list = evt_env.data if isinstance(evt_env.data, list) else []

    missing: list[str] = []
    try:
        uptime_s = round(time.time() - psutil.boot_time(), 1)
    except Exception:
        uptime_s = None
        missing.append("uptime_seconds")

    disks: list[dict[str, Any]] = []
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in part.opts or not part.fstype:
            continue
        try:
            u = psutil.disk_usage(part.mountpoint)
            disks.append({
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
                "total_gb": round(u.total / (1024**3), 2),
                "free_gb": round(u.free / (1024**3), 2),
                "percent": u.percent,
            })
        except Exception:
            continue

    services_running = 0
    stopped_auto: list[str] = []
    for s in svc_list:
        sd = s if isinstance(s, dict) else (s.model_dump() if hasattr(s, "model_dump") else {})
        status = str(sd.get("status", "")).lower()
        start_type = str(sd.get("start_type", "")).lower()
        if status == "running":
            services_running += 1
        elif start_type == "automatic" and status == "stopped":
            stopped_auto.append(str(sd.get("name", "UNKNOWN")))

    ram_pct = res_data.get("ram_percent")
    cpu_pct = res_data.get("cpu_percent")
    overall = str(eval_res.get("overall_status", "HEALTHY")) if isinstance(eval_res, dict) else "HEALTHY"
    if isinstance(ram_pct, (int, float)) and ram_pct >= 90:
        severity = "HIGH"
    elif stopped_auto or (isinstance(ram_pct, (int, float)) and ram_pct >= 80):
        severity = "MEDIUM"
    else:
        severity = "INFO"

    pending_restart = _check_pending_restart_readonly()
    if pending_restart is None:
        missing.append("pending_restart")

    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()

    return SystemHealthObservation(
        collection_ts=t0,
        severity=severity,  # type: ignore[arg-type]
        os_name=str(os_data.get("os_name") or platform.system()),
        os_version=str(os_data.get("os_version") or platform.version()),
        os_build=str(os_data.get("os_release") or platform.release()),
        uptime_seconds=uptime_s,
        cpu_percent=float(cpu_pct) if isinstance(cpu_pct, (int, float)) else psutil.cpu_percent(interval=None),
        ram_percent=vm.percent,
        ram_available_gb=round(vm.available / (1024**3), 2),
        ram_total_gb=round(vm.total / (1024**3), 2),
        swap_percent=sw.percent,
        disks=disks,
        services_total=len(svc_list),
        services_running=services_running,
        services_stopped_auto=stopped_auto[:25],
        recent_event_errors_count=len(evt_list),
        windows_update_status="PENDING_RESTART" if pending_restart is True else ("NO_PENDING_RESTART" if pending_restart is False else "UNKNOWN"),
        pending_restart=pending_restart,
        overall_health=overall,
        missing_fields=missing,
    )


def discover_diagnostic_providers() -> list[DiagnosticProviderRecord]:
    """Read-only capability discovery ONLY — never launches repair tools."""
    specs = [
        ("win_eventlog", "Windows Event Log (wevtutil)", "DIAGNOSTIC", "wevtutil", True, "Read-only metadata inspection."),
        ("win_sfc", "System File Checker (sfc.exe)", "OS_REPAIR", "sfc", True, "Repair execution strictly disabled on physical host."),
        ("win_dism", "DISM Component Repair (dism.exe)", "OS_REPAIR", "dism", True, "Repair execution strictly disabled on physical host."),
        ("win_sc", "Service Control Manager (sc.exe)", "SERVICE_MANAGEMENT", "sc", True, "Read-only discovery; host service mutation blocked."),
        ("win_wu", "Windows Update Diagnostics", "UPDATE_RECOVERY", None, True, "Pending-restart read-only check only; update mutation blocked."),
        ("win_storage", "Storage Health Diagnostics", "STORAGE_DIAGNOSTIC", "powershell", True, "psutil disk usage available; destructive storage ops blocked."),
        ("win_reliability", "Application Reliability Records", "APP_RELIABILITY", None, True, "EventLog/fixture observation only; no OS mutation."),
        ("win_recovery", "Windows Recovery Environment (reagentc)", "OS_RECOVERY", "reagentc", True, "Discovery only; no recovery partition changes."),
        ("win_backup", "Backup & Restore Provider", "BACKUP_RESTORE", "wbadmin", True, "Presence check only; no automatic system restore."),
    ]
    out: list[DiagnosticProviderRecord] = []
    for pid, name, cat, exe, req_admin, note in specs:
        found = bool(shutil.which(exe)) if exe else (os.name == "nt")
        state = CapabilityState.AVAILABLE if found else CapabilityState.UNAVAILABLE
        if pid in ("win_sfc", "win_dism", "win_recovery", "win_backup") and found:
            # Executable exists on host, repair itself stays disabled (no admin invocation here)
            state = CapabilityState.INSUFFICIENT_PERMISSIONS
        out.append(
            DiagnosticProviderRecord(
                provider_id=pid,
                provider_name=name,
                category=cat,
                capability_state=state,
                read_only_supported=True,
                repair_enabled_on_host=False,
                requires_admin_for_repair=req_admin,
                executable_found=found,
                notes=note,
            )
        )
    return out


def analyze_service_failures(obs: SystemHealthObservation) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for svc in obs.services_stopped_auto:
        findings.append({
            "finding_id": f"SVCF-{uuid.uuid4().hex[:8].upper()}",
            "service_name": svc,
            "classification": ServiceFailureClass.OBSERVED_SERVICE_FAILURE.value,
            "note": "Automatic-startup service observed stopped (may be benign trigger-start; verify before proposing recovery).",
            "host_mutation_allowed": False,
            "recommended_category": RecoveryCategory.TEST_SERVICE_RECOVERY.value,
            "detected_ts": time.time(),
        })
    return findings


def _redact_mapping(data: Any) -> Any:
    if isinstance(data, dict):
        return {
            k: ("[REDACTED]" if any(sk in str(k).lower() for sk in SENSITIVE_CONFIG_KEYS) else _redact_mapping(v))
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [_redact_mapping(x) for x in data]
    return data


def _parse_config(path: Path) -> dict[str, Any]:
    suf = path.suffix.lower()
    raw = path.read_text(encoding="utf-8")
    if suf == ".json":
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else {"value": obj}
    if suf in (".yaml", ".yml"):
        import yaml

        obj = yaml.safe_load(raw)
        return obj if isinstance(obj, dict) else {"value": obj}
    if suf == ".toml":
        return tomllib.loads(raw)
    if suf == ".ini":
        cp = configparser.ConfigParser()
        cp.read_string(raw)
        return {sec: dict(cp[sec]) for sec in cp.sections()}
    raise ValueError(f"Unsupported config format: {suf}")


def canonical_config_hash(data: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()


def assess_config_drift(baseline_data: dict[str, Any], target_path: Path, required_keys: list[str] | None = None) -> dict[str, Any]:
    """Compare a live authorized config file against a trusted baseline with strict secret redaction."""
    try:
        current = _parse_config(target_path)
    except Exception as exc:
        return {
            "drift_detected": True,
            "status": "CONFIGURATION_FAILURE",
            "error": str(exc),
            "baseline_hash": canonical_config_hash(baseline_data),
            "current_hash": None,
            "missing_required_keys": list(required_keys or []),
            "changed_keys_redacted": {},
        }
    b_hash = canonical_config_hash(baseline_data)
    c_hash = canonical_config_hash(current)
    missing = [k for k in (required_keys or []) if k not in current]
    changed: dict[str, dict[str, Any]] = {}
    all_keys = set(baseline_data.keys()) | set(current.keys())
    for k in sorted(all_keys):
        if baseline_data.get(k) != current.get(k):
            red_b = _redact_mapping({k: baseline_data.get(k)})[k]
            red_c = _redact_mapping({k: current.get(k)})[k]
            changed[k] = {"expected": red_b, "observed": red_c}
    return {
        "drift_detected": b_hash != c_hash or bool(missing),
        "status": "CONFIGURATION_FAILURE" if missing else ("DRIFTED" if b_hash != c_hash else "ALIGNED"),
        "baseline_hash": b_hash,
        "current_hash": c_hash,
        "missing_required_keys": missing,
        "changed_keys_redacted": changed,
    }


def diagnose_app_dependencies(declared_deps: list[str]) -> dict[str, Any]:
    """Check local Python package availability without installing or downloading anything."""
    installed: dict[str, str] = {}
    try:
        for dist in importlib.metadata.distributions():
            name = (dist.metadata.get("Name") or "").lower()
            if name:
                installed[name] = dist.version
    except Exception:
        return {"status": "INSUFFICIENT_EVIDENCE", "missing": [], "present": [], "note": "Metadata unavailable."}

    present, missing = [], []
    for raw in declared_deps:
        pkg = raw.split("==")[0].split(">=")[0].split("<=")[0].strip().lower()
        if not pkg:
            continue
        if pkg in installed:
            present.append({"name": pkg, "installed_version": installed[pkg], "declared": raw})
        else:
            missing.append({"name": pkg, "declared": raw})
    return {
        "status": "DEPENDENCY_FAILURE" if missing else "HEALTHY",
        "present": present,
        "missing": missing,
        "auto_install_enabled": False,
    }


def deterministic_root_cause_analysis(
    *,
    incident_id: str,
    target_id: str,
    symptoms: list[str],
    evidence_refs: list[str],
    failure_hint: str = "UNKNOWN",
) -> RootCauseRecord:
    """Deterministic local RCA — ignores untrusted embedded log instructions."""
    cause_map = {
        "APP_CRASH": ("Owned application process exited or failed health endpoint check.", [RecoveryCategory.APPLICATION_RESTART]),
        "CONFIG_DRIFT": ("Application configuration diverged from trusted baseline hash.", [RecoveryCategory.APPLICATION_CONFIGURATION_RESTORE]),
        "FILE_INTEGRITY": ("Authorized application file SHA-256 diverged from trusted manifest.", [RecoveryCategory.APPLICATION_FILE_RESTORE]),
        "DEPENDENCY_FAILURE": ("Declared local dependency missing or version mismatched.", [RecoveryCategory.DEPENDENCY_RECOVERY_PROPOSAL]),
        "SERVICE_STOPPED": ("Automatic-startup service observed stopped.", [RecoveryCategory.TEST_SERVICE_RECOVERY, RecoveryCategory.RECOVERY_ESCALATION]),
    }
    cause, cats = cause_map.get(failure_hint, ("Insufficient evidence to confirm root cause.", [RecoveryCategory.SYSTEM_INTEGRITY_DIAGNOSTIC]))
    return RootCauseRecord(
        incident_id=incident_id,
        target_id=target_id,
        observed_symptoms=symptoms,
        supporting_evidence=evidence_refs,
        alternative_hypotheses=["Transient resource contention", "Manual operator change", "Unrelated upstream dependency outage"],
        most_plausible_cause=cause,
        is_verified_root_cause=False,
        evidence_confidence=0.82 if failure_hint in cause_map else 0.35,
        missing_evidence=["Full crash dump", "Kernel ETW trace"] if failure_hint not in ("CONFIG_DRIFT", "FILE_INTEGRITY") else ["Operator change ticket"],
        recommended_diagnostics=["Re-verify health check", "Inspect recent EventLog entries", "Validate file/config SHA-256"],
        proposed_recovery_categories=cats,
    )
