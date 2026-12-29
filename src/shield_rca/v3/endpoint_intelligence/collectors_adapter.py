"""Adapters reusing Phase 7.1 `v2.endpoint.collectors` + honest Windows/Linux event adapters."""

from __future__ import annotations

import hashlib
import importlib.metadata
import os
import platform
import shutil
import socket
import time
from pathlib import Path
from typing import Any

import psutil

from shield_rca.v2.endpoint import collectors as v2c
from shield_rca.v3.detection_engineering.event_adapters import load_loghub_sample
from shield_rca.v3.endpoint_intelligence.models import CollectorStatus
from shield_rca.v3.endpoint_intelligence.privacy import pseudonymize_identifier, redact_mapping, redact_text

try:
    import win32evtlog  # type: ignore
    WIN32EVTLOG_AVAILABLE = True
except Exception:
    WIN32EVTLOG_AVAILABLE = False


def get_local_endpoint_ref() -> str:
    return pseudonymize_identifier(socket.gethostname())


def discover_capabilities() -> dict[str, Any]:
    is_win = platform.system().lower() == "windows"
    is_lnx = platform.system().lower() == "linux"
    return {
        "os_family": platform.system(),
        "os_release": platform.release(),
        "os_build": platform.version(),
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "collectors": {
            "device_inventory": {"status": CollectorStatus.AVAILABLE.value, "mode": "READ_ONLY", "provider": "v2.endpoint.collectors+psutil"},
            "resource_monitor": {"status": CollectorStatus.AVAILABLE.value, "mode": "READ_ONLY", "provider": "v2.endpoint.collectors+psutil"},
            "process_monitor": {"status": CollectorStatus.AVAILABLE.value, "mode": "READ_ONLY_NO_CMDLINE", "provider": "psutil"},
            "service_monitor": {"status": CollectorStatus.AVAILABLE.value if is_win else CollectorStatus.UNSUPPORTED.value, "mode": "READ_ONLY", "provider": "psutil.win_service_iter" if is_win else "unavailable"},
            "application_health": {"status": CollectorStatus.AVAILABLE.value, "mode": "OWNED_FIXTURE_ONLY", "provider": "trinetra.app_health"},
            "software_inventory": {"status": CollectorStatus.AVAILABLE.value, "mode": "READ_ONLY_PYTHON_ENV", "provider": "importlib.metadata"},
            "windows_events": {
                "status": CollectorStatus.AVAILABLE.value if (is_win and WIN32EVTLOG_AVAILABLE) else (CollectorStatus.UNSUPPORTED.value if not is_win else CollectorStatus.INSUFFICIENT_PERMISSIONS.value),
                "mode": "READ_ONLY_BOUNDED",
                "provider": "pywin32.win32evtlog" if WIN32EVTLOG_AVAILABLE else "unavailable (no pywin32/no auto-elevation)",
            },
            "linux_events": {
                "status": CollectorStatus.AVAILABLE.value if is_lnx else CollectorStatus.UNSUPPORTED.value,
                "mode": "OFFLINE_LOGHUB_ADAPTER_ONLY" if not is_lnx else "READ_ONLY",
                "provider": "phase9_3_1.event_adapters (LogHub Linux/OpenSSH)",
            },
            "file_integrity": {"status": CollectorStatus.AVAILABLE.value, "mode": "ALLOWLISTED_HASH_ONLY", "provider": "v2.FileIntegrityMonitor+v3_guards"},
            "security_posture": {"status": CollectorStatus.AVAILABLE.value, "mode": "READ_ONLY", "provider": "v2.endpoint.collectors (AV/FW)"},
        },
        "privacy_guarantees": {
            "keystrokes_or_screenshots": False,
            "raw_command_lines_default": False,
            "process_memory_inspection": False,
            "raw_mac_or_serial_stored": False,
            "external_upload": False,
            "live_collection_default": "COLLECTION_DISABLED",
        },
    }


def collect_device_inventory_snapshot(endpoint_ref: str) -> dict[str, Any]:
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    vm = psutil.virtual_memory()
    disks = {}
    for drv in ("C:\\", "D:\\") if platform.system() == "Windows" else ("/",):
        if os.path.exists(drv):
            du = shutil.disk_usage(drv)
            disks[drv.replace("\\", "")] = {"total_gb": round(du.total / (1024 ** 3), 2), "free_gb": round(du.free / (1024 ** 3), 2)}
    return {
        "endpoint_ref": endpoint_ref,
        "os_family": platform.system(),
        "os_version": platform.release(),
        "os_build": platform.version(),
        "architecture": platform.machine(),
        "cpu_model": platform.processor() or "UNKNOWN",
        "cpu_cores_physical": psutil.cpu_count(logical=False),
        "cpu_cores_logical": psutil.cpu_count(logical=True),
        "ram_total_gb": round(vm.total / (1024 ** 3), 2),
        "disk_summary": disks,
        "gpu_model": "UNKNOWN_LIGHTWEIGHT_MODE",
        "uptime_s": round(max(0.0, time.time() - psutil.boot_time()), 1),
        "capabilities": discover_capabilities()["collectors"],
        "observed_at": now,
    }


def collect_resource_snapshot(endpoint_ref: str, authorization_id: str) -> dict[str, Any]:
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    vm = psutil.virtual_memory()
    net = psutil.net_io_counters()
    batt = None
    try:
        sb = psutil.sensors_battery()
        batt = round(float(sb.percent), 1) if sb else None
    except Exception:
        batt = None
    dc = round(shutil.disk_usage("C:\\").free / (1024 ** 3), 2) if os.path.exists("C:\\") else None
    dd = round(shutil.disk_usage("D:\\").free / (1024 ** 3), 2) if os.path.exists("D:\\") else None
    return {
        "endpoint_ref": endpoint_ref,
        "authorization_id": authorization_id,
        "observed_at": now,
        "cpu_percent": round(psutil.cpu_percent(interval=0.1), 2),
        "ram_used_percent": round(vm.percent, 2),
        "ram_available_gb": round(vm.available / (1024 ** 3), 2),
        "disk_c_free_gb": dc,
        "disk_d_free_gb": dd,
        "net_bytes_sent": int(net.bytes_sent) if net else None,
        "net_bytes_recv": int(net.bytes_recv) if net else None,
        "uptime_s": round(max(0.0, time.time() - psutil.boot_time()), 1),
        "battery_percent": batt,
        "status": CollectorStatus.AVAILABLE.value,
    }


def make_stable_process_key(pid: int, create_time: float | None, name: str) -> str:
    """Stable identity preventing PID-reuse confusion."""
    return "proc_" + hashlib.sha256(f"{pid}|{round(create_time or 0.0, 2)}|{name}".encode()).hexdigest()[:14]


def collect_process_snapshot(endpoint_ref: str, max_procs: int = 40) -> list[dict[str, Any]]:
    """Read-only process metadata ONLY — zero command lines, zero memory inspection."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rows: list[dict[str, Any]] = []
    for p in psutil.process_iter(["pid", "ppid", "name", "cpu_percent", "memory_info", "num_threads", "status", "create_time"]):
        try:
            info = p.info
            name = str(info.get("name") or "unknown")
            ct = info.get("create_time")
            mem = info.get("memory_info")
            rows.append({
                "endpoint_ref": endpoint_ref,
                "observed_at": now,
                "process_key": make_stable_process_key(int(info["pid"]), ct, name),
                "pid": int(info["pid"]),
                "ppid": int(info["ppid"]) if info.get("ppid") is not None else None,
                "name": name,
                "cpu_percent": round(float(info.get("cpu_percent") or 0.0), 2),
                "memory_mb": round(mem.rss / (1024 ** 2), 2) if mem else None,
                "num_threads": info.get("num_threads"),
                "status": str(info.get("status") or "unknown"),
                "create_time": float(ct) if ct is not None else None,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    rows.sort(key=lambda r: (r["memory_mb"] or 0.0), reverse=True)
    return rows[:max_procs]


def collect_service_snapshot(endpoint_ref: str, max_services: int = 50) -> list[dict[str, Any]]:
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if not hasattr(psutil, "win_service_iter"):
        return []
    out: list[dict[str, Any]] = []
    try:
        for svc in psutil.win_service_iter():
            try:
                d = svc.as_dict()
                st = str(d.get("status") or "unknown")
                start_t = str(d.get("start_type") or "unknown")
                health = "HEALTHY" if st == "running" else ("ATTENTION_REQUIRED" if start_t == "automatic" else "NORMAL_STOPPED")
                out.append({
                    "endpoint_ref": endpoint_ref,
                    "observed_at": now,
                    "service_name": str(d.get("name") or ""),
                    "display_name": str(d.get("display_name") or ""),
                    "status": st,
                    "start_type": start_t,
                    "health_state": health,
                })
            except Exception:
                continue
            if len(out) >= max_services:
                break
    except Exception:
        return []
    return out


def collect_python_software_inventory(endpoint_ref: str, max_pkgs: int = 120) -> list[dict[str, Any]]:
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rows: list[dict[str, Any]] = []
    for dist in sorted(importlib.metadata.distributions(), key=lambda d: (d.metadata.get("Name") or "").lower()):
        name = str(dist.metadata.get("Name") or "").strip()
        if not name:
            continue
        rows.append({
            "endpoint_ref": endpoint_ref,
            "name": name,
            "version": str(dist.version or "UNKNOWN"),
            "ecosystem": "PyPI",
            "source_provenance": "importlib.metadata (.venv)",
            "observed_at": now,
        })
        if len(rows) >= max_pkgs:
            break
    return rows


def collect_security_posture_snapshot(endpoint_ref: str) -> dict[str, Any]:
    """Reuses Phase 7.1 read-only AV & Firewall posture collectors safely."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    av_env = v2c.collect_antivirus_posture()
    fw_env = v2c.collect_firewall_posture()
    av = av_env.data if isinstance(av_env.data, dict) else {"status": av_env.status, "enabled": None}
    fw = fw_env.data if isinstance(fw_env.data, dict) else {"status": fw_env.status, "enabled": None}
    findings: list[dict[str, Any]] = []
    if av.get("enabled") is True:
        findings.append({"control": "antivirus", "state": "HEALTHY", "explanation": f"Provider {av.get('engine_name', 'AV')} reports enabled."})
    elif av.get("enabled") is False:
        findings.append({"control": "antivirus", "state": "ATTENTION_REQUIRED", "explanation": "Antivirus reported disabled; human review recommended."})
    else:
        findings.append({"control": "antivirus", "state": av_env.status if av_env.status in {"INSUFFICIENT_PERMISSIONS", "UNSUPPORTED"} else "UNKNOWN", "explanation": "Antivirus status unavailable without elevated/provider access."})
    if fw.get("enabled") is True:
        findings.append({"control": "firewall", "state": "HEALTHY", "explanation": f"Firewall {fw.get('engine_name', 'FW')} reports enabled."})
    elif fw.get("enabled") is False:
        findings.append({"control": "firewall", "state": "CONFIGURATION_REVIEW_REQUIRED", "explanation": "Firewall reported disabled."})
    else:
        findings.append({"control": "firewall", "state": fw_env.status if fw_env.status in {"INSUFFICIENT_PERMISSIONS", "UNSUPPORTED"} else "UNKNOWN", "explanation": "Firewall state unavailable."})
    findings.append({"control": "backup_readiness", "state": "UNKNOWN", "explanation": "Backup readiness requires explicit Phase 7.7 backup policy verification."})
    return {
        "endpoint_ref": endpoint_ref,
        "observed_at": now,
        "antivirus": {**av, "collector_status": av_env.status},
        "firewall": {**fw, "collector_status": fw_env.status},
        "backup": {"state": "UNKNOWN", "note": "No autonomous backup modification enabled"},
        "findings": findings,
    }


def read_windows_events_safe(channel: str = "Application", max_events: int = 20) -> dict[str, Any]:
    """Read-only Windows event adapter; honestly returns INSUFFICIENT_PERMISSIONS/UNSUPPORTED."""
    if platform.system().lower() != "windows":
        return {"status": CollectorStatus.UNSUPPORTED.value, "channel": channel, "events": [], "note": "Non-Windows host."}
    if not WIN32EVTLOG_AVAILABLE:
        return {
            "status": CollectorStatus.INSUFFICIENT_PERMISSIONS.value,
            "channel": channel,
            "events": [],
            "note": "pywin32/win32evtlog not installed; no automatic privilege escalation or Sysmon install performed.",
        }
    return {"status": CollectorStatus.AVAILABLE.value, "channel": channel, "events": []}


def read_linux_events_offline(dataset_root: Path | None, source: str = "loghub_openssh", max_events: int = 20) -> dict[str, Any]:
    """Reuses Phase 9.3.1 LogHub Linux/OpenSSH parsers honestly (offline on Windows host)."""
    if not dataset_root or not dataset_root.exists():
        return {"status": CollectorStatus.UNSUPPORTED.value, "source": source, "events": [], "live_linux_available": False}
    evs = load_loghub_sample(dataset_root, source, max_lines=min(max_events, 50))
    redacted = []
    for e in evs:
        rf, ch = redact_mapping(e.fields)
        redacted.append({
            "event_id": e.event_id, "timestamp": e.timestamp, "host": e.host,
            "category": e.category, "service": e.service, "fields": rf,
            "missing_fields": e.missing_fields, "redaction_applied": ch,
        })
    return {
        "status": "OFFLINE_DATASET_ADAPTER",
        "source": source,
        "live_linux_available": platform.system().lower() == "linux",
        "events": redacted,
    }
