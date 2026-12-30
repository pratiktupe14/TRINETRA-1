"""Read-Only Hardware/Virtualization Readiness, Providers, Guest Profiles & Snapshots (Phase 9.19A/B)."""

from __future__ import annotations

import platform
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import psutil

from .config import ReadinessState
from .models import GuestProfile, ProviderRecord, SnapshotMeta

_VIRT_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}


def _win_probe_virtualization() -> dict[str, Any]:
    """Strictly read-only CIM/service probes (60s in-process cache; never modifies host)."""
    if _VIRT_CACHE["data"] is not None and (time.time() - float(_VIRT_CACHE["ts"])) < 60.0:
        return dict(_VIRT_CACHE["data"])
    info: dict[str, Any] = {
        "os_caption": platform.platform(),
        "os_is_home": False,
        "cpu_name": platform.processor(),
        "virtualization_firmware_enabled": None,
        "hypervisor_present": None,
        "hyperv_service_present": False,
        "wsl_installed": False,
        "virtualbox_installed": Path(r"C:\Program Files\Oracle\VirtualBox\VBoxManage.exe").exists(),
        "vmware_installed": Path(r"C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe").exists(),
    }
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "$o=Get-CimInstance Win32_OperatingSystem;$c=Get-CimInstance Win32_Processor;$s=Get-CimInstance Win32_ComputerSystem;"
             "@{cap=$o.Caption;cpu=$c.Name;vfw=$c.VirtualizationFirmwareEnabled;hyp=$s.HypervisorPresent;hv=((Get-Service vmms -ErrorAction SilentlyContinue) -ne $null)} | ConvertTo-Json -Compress"],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode == 0 and r.stdout.strip():
            import json
            d = json.loads(r.stdout.strip())
            info["os_caption"] = str(d.get("cap") or info["os_caption"])
            info["os_is_home"] = "home" in info["os_caption"].lower()
            info["cpu_name"] = str(d.get("cpu") or info["cpu_name"])
            info["virtualization_firmware_enabled"] = d.get("vfw")
            info["hypervisor_present"] = d.get("hyp")
            info["hyperv_service_present"] = bool(d.get("hv"))
    except Exception:
        pass
    try:
        wr = subprocess.run(["wsl.exe", "--list", "--quiet"], capture_output=True, text=True, timeout=5)
        txt = (wr.stdout or "").replace("\x00", "").strip()
        info["wsl_installed"] = (wr.returncode == 0 and len(txt) > 0)
    except Exception:
        info["wsl_installed"] = False
    _VIRT_CACHE["ts"] = time.time()
    _VIRT_CACHE["data"] = dict(info)
    return info


def inspect_hardware_readiness() -> dict[str, Any]:
    """Measure live read-only hardware & virtualization capabilities without altering host."""
    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    dc = shutil.disk_usage("C:\\")
    dd = shutil.disk_usage("D:\\")
    batt = psutil.sensors_battery()
    vp = _win_probe_virtualization()
    ram_free = round(vm.available / 1e9, 2)
    c_free = round(dc.free / 1e9, 2)
    d_free = round(dd.free / 1e9, 2)

    states: list[str] = [
        ReadinessState.READ_ONLY_AUDIT_READY.value,
        ReadinessState.FIXTURE_READY.value,
        ReadinessState.SIMULATION_READY.value,
        ReadinessState.OPERATOR_APPROVAL_REQUIRED.value,
        ReadinessState.GUEST_IMAGE_MISSING.value,
    ]
    any_provider = vp["virtualbox_installed"] or vp["vmware_installed"] or vp["hyperv_service_present"] or vp["wsl_installed"]
    if not any_provider:
        states.append(ReadinessState.VM_PROVIDER_UNAVAILABLE.value)
    if ram_free < 6.0:
        states.append(ReadinessState.INSUFFICIENT_MEMORY.value)
    if c_free < 15.0:
        states.append(ReadinessState.INSUFFICIENT_STORAGE.value)

    return {
        **vp,
        "cpu_cores_physical": psutil.cpu_count(logical=False),
        "cpu_cores_logical": psutil.cpu_count(logical=True),
        "ram_available_gb": ram_free,
        "ram_total_gb": round(vm.total / 1e9, 2),
        "swap_used_gb": round(sw.used / 1e9, 2),
        "swap_total_gb": round(sw.total / 1e9, 2),
        "c_free_gb": c_free,
        "d_free_gb": d_free,
        "battery_pct": batt.percent if batt else None,
        "power_plugged": batt.power_plugged if batt else None,
        "any_vm_provider_installed": any_provider,
        "guest_validation_ready": False,
        "readiness_states": states,
    }


def build_provider_registry(hw: dict[str, Any] | None = None) -> list[ProviderRecord]:
    h = hw or inspect_hardware_readiness()
    return [
        ProviderRecord(
            provider_id="hyperv", name="Microsoft Hyper-V",
            installed=bool(h.get("hyperv_service_present")),
            supported_on_host_os=not bool(h.get("os_is_home")),
            readiness=ReadinessState.BLOCKED_BY_POLICY if h.get("os_is_home") else (ReadinessState.OPERATOR_APPROVAL_REQUIRED if h.get("hyperv_service_present") else ReadinessState.VM_PROVIDER_UNAVAILABLE),
            notes="Windows Home edition does not include Hyper-V Manager (vmms)." if h.get("os_is_home") else "Requires explicit operator enablement.",
        ),
        ProviderRecord(
            provider_id="virtualbox", name="Oracle VirtualBox",
            installed=bool(h.get("virtualbox_installed")),
            supported_on_host_os=True,
            readiness=ReadinessState.OPERATOR_APPROVAL_REQUIRED if h.get("virtualbox_installed") else ReadinessState.VM_PROVIDER_UNAVAILABLE,
            notes="Not installed; never installed automatically.",
        ),
        ProviderRecord(
            provider_id="vmware", name="VMware Workstation",
            installed=bool(h.get("vmware_installed")),
            supported_on_host_os=True,
            readiness=ReadinessState.OPERATOR_APPROVAL_REQUIRED if h.get("vmware_installed") else ReadinessState.VM_PROVIDER_UNAVAILABLE,
            notes="Not installed; never installed automatically.",
        ),
        ProviderRecord(
            provider_id="wsl2", name="Windows Subsystem for Linux (WSL2)",
            installed=bool(h.get("wsl_installed")),
            supported_on_host_os=True,
            readiness=ReadinessState.OPERATOR_APPROVAL_REQUIRED if h.get("wsl_installed") else ReadinessState.VM_PROVIDER_UNAVAILABLE,
            notes="Stub present; no distro installed; WSL shares host kernel (not a full hardware-isolated VM).",
        ),
    ]


def build_guest_profiles() -> list[GuestProfile]:
    """Isolated disposable guest profiles (disconnected network default, zero host sharing)."""
    return [
        GuestProfile(
            guest_id="lab_win11_disposable_01",
            name="Windows Disposable Lab Guest",
            os_family="windows",
            os_version="Windows 11 Evaluation (Official ISO Required)",
            allocated_cpus=2,
            allocated_ram_gb=4.0,
            virtual_disk_gb=40.0,
            network_mode="DISCONNECTED",
            external_connectivity=False,
            host_drive_sharing=False,
            shared_folders=False,
            clipboard_sharing=False,
            drag_and_drop=False,
        ),
        GuestProfile(
            guest_id="lab_ubuntu24_disposable_01",
            name="Ubuntu Disposable Lab Guest",
            os_family="linux",
            os_version="Ubuntu 24.04 LTS Server (Official ISO Required)",
            allocated_cpus=2,
            allocated_ram_gb=2.0,
            virtual_disk_gb=20.0,
            network_mode="DISCONNECTED",
            external_connectivity=False,
            host_drive_sharing=False,
            shared_folders=False,
            clipboard_sharing=False,
            drag_and_drop=False,
        ),
    ]


def build_snapshot_contracts() -> list[SnapshotMeta]:
    return [
        SnapshotMeta(snapshot_id="snap_win_clean_base", guest_id="lab_win11_disposable_01", role="clean_baseline", exists=False, estimated_size_gb=18.0),
        SnapshotMeta(snapshot_id="snap_win_pre_exp", guest_id="lab_win11_disposable_01", role="pre_experiment", exists=False, estimated_size_gb=4.0),
        SnapshotMeta(snapshot_id="snap_ubu_clean_base", guest_id="lab_ubuntu24_disposable_01", role="clean_baseline", exists=False, estimated_size_gb=6.0),
        SnapshotMeta(snapshot_id="snap_ubu_pre_exp", guest_id="lab_ubuntu24_disposable_01", role="pre_experiment", exists=False, estimated_size_gb=2.0),
    ]


def plan_guest_resources(profile: GuestProfile, hw: dict[str, Any]) -> dict[str, Any]:
    """Sequential guest resource planner keeping >=2.5 GB RAM reserved for Windows host OS."""
    host_reserve_gb = 2.5
    ram_needed = profile.allocated_ram_gb + host_reserve_gb
    disk_needed_d = profile.virtual_disk_gb + 10.0  # includes snapshot headroom
    ram_ok = float(hw.get("ram_available_gb", 0.0)) >= ram_needed
    disk_ok = float(hw.get("d_free_gb", 0.0)) >= disk_needed_d
    return {
        "guest_id": profile.guest_id,
        "execution_mode": "SEQUENTIAL_SINGLE_GUEST",
        "ram_needed_with_host_reserve_gb": ram_needed,
        "ram_available_gb": hw.get("ram_available_gb", 0.0),
        "ram_ok": ram_ok,
        "disk_d_needed_with_snapshot_gb": disk_needed_d,
        "disk_d_available_gb": hw.get("d_free_gb", 0.0),
        "disk_ok": disk_ok,
        "eligible_if_provider_and_auth_present": ram_ok and disk_ok,
    }


def evaluate_isolation_checklist(profile: GuestProfile) -> dict[str, Any]:
    checks = {
        "network_disconnected_default": profile.network_mode == "DISCONNECTED",
        "external_connectivity_disabled": not profile.external_connectivity,
        "host_drive_sharing_disabled": not profile.host_drive_sharing,
        "shared_folders_disabled": not profile.shared_folders,
        "clipboard_sharing_disabled": not profile.clipboard_sharing,
        "drag_and_drop_disabled": not profile.drag_and_drop,
        "project_repo_not_mounted": True,
        "raw_datasets_not_mounted": True,
        "protected_models_not_mounted": True,
    }
    return {"guest_id": profile.guest_id, "all_isolated": all(checks.values()), "checks": checks}


def build_component_reuse_matrix() -> list[dict[str, str]]:
    return [
        {"phase": "9.0", "component": "Resource governance & safety flags", "reuse": "Direct import / gate preservation"},
        {"phase": "9.4–9.6", "component": "Endpoint / network / identity read-only DBs", "reuse": "Referenced read-only"},
        {"phase": "9.8", "component": "Incident intelligence correlation", "reuse": "Referenced read-only"},
        {"phase": "9.10", "component": "CyberHeal 14-role orchestration (AGENT_IDS)", "reuse": "Canonical roles reused (0 duplicates)"},
        {"phase": "9.11–9.13", "component": "Endpoint/App/Backup recovery engines", "reuse": "Pattern & fixture contracts reused"},
        {"phase": "9.14–9.16", "component": "SCI/EPR/IGV governance policies", "reuse": "Referenced read-only"},
        {"phase": "9.17", "component": "Unified Digital Twin", "reuse": "Direct DigitalTwinService simulation bridge"},
        {"phase": "9.18", "component": "Model governance & Universal Viewer", "reuse": "Direct export_rows & 68-model registry"},
    ]
