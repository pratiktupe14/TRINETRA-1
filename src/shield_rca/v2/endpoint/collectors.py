"""Modular Read-Only Endpoint Telemetry Collectors (Phase 7.1).

Strictly read-only, privacy-minimized, error-isolated collectors:
- Zero command-line secrets, environment variables, process memory, or keystrokes.
- Zero raw hardware serial numbers in public/serialized output.
- Zero process termination, service mutation, firewall edits, or Defender changes.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import socket
import subprocess
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

import psutil

from ..endpoint_schema import (
    AntivirusStatus,
    CollectionPermissionStatus,
    DeviceIdentity,
    EvidenceProvenance,
    FileIntegrityEvent,
    FirewallStatus,
    InstalledSoftwareMeta,
    NetworkConnectionMeta,
    OSInfo,
    ProcessMetadata,
    ResourceUtilization,
    SecurityEventMeta,
    ServiceHealth,
)

EXCLUDED_FIM_PARTS = frozenset({
    ".git",
    ".venv",
    ".venv_cuda",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "runtime_logs",
})

EXCLUDED_FIM_SUFFIXES = frozenset({
    ".db",
    ".db-wal",
    ".db-shm",
    ".sqlite",
    ".pt",
    ".pth",
    ".joblib",
    ".pkl",
    ".pcap",
    ".zip",
    ".binetflow",
    ".env",
})


@dataclass
class CollectorEnvelope:
    collector_name: str
    collected_at_ts: float
    duration_ms: float
    status: str  # OK | DEGRADED | UNAVAILABLE | INSUFFICIENT_PERMISSIONS | ERROR | TIMEOUT
    permission_status: CollectionPermissionStatus
    provenance: EvidenceProvenance
    data: Any
    missing_features: list[str] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["permission_status"] = self.permission_status.value
        d["provenance"] = self.provenance.value
        return d


def _run_collector_safe(
    name: str,
    fn: Callable[[], tuple[Any, CollectionPermissionStatus, EvidenceProvenance, list[str], str]],
) -> CollectorEnvelope:
    t0 = time.perf_counter()
    try:
        data, perm, prov, missing, status = fn()
        return CollectorEnvelope(
            collector_name=name,
            collected_at_ts=time.time(),
            duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            status=status,
            permission_status=perm,
            provenance=prov,
            data=data,
            missing_features=missing,
        )
    except PermissionError as exc:
        return CollectorEnvelope(
            collector_name=name,
            collected_at_ts=time.time(),
            duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            status="INSUFFICIENT_PERMISSIONS",
            permission_status=CollectionPermissionStatus.DENIED,
            provenance=EvidenceProvenance.LOCAL_READ_ONLY_AGENT,
            data=None,
            missing_features=[f"{name}_permission_denied"],
            error=str(exc),
        )
    except Exception as exc:
        return CollectorEnvelope(
            collector_name=name,
            collected_at_ts=time.time(),
            duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            status="ERROR",
            permission_status=CollectionPermissionStatus.PARTIAL,
            provenance=EvidenceProvenance.LOCAL_READ_ONLY_AGENT,
            data=None,
            missing_features=[f"{name}_error"],
            error=str(exc)[:240],
        )


def _hash_identifier(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8", errors="ignore")).hexdigest()[:16]


def collect_device_info() -> CollectorEnvelope:
    def _impl():
        host = socket.gethostname()
        vm = psutil.virtual_memory()
        payload = {
            "device_id": f"LOCAL-{_hash_identifier(host).upper()}",
            "display_name": "Authorized Local Endpoint",
            "hostname_hash": _hash_identifier(host),
            "os_family": platform.system().upper(),
            "os_version": platform.version(),
            "architecture": platform.machine(),
            "logical_cpus": psutil.cpu_count(logical=True) or 0,
            "physical_cpus": psutil.cpu_count(logical=False) or 0,
            "total_ram_gb": round(vm.total / (1024 ** 3), 2),
            "authorized_scope": "AUTHORIZED_LOCAL_READ_ONLY",
            "identity": DeviceIdentity(
                device_id=f"LOCAL-{_hash_identifier(host).upper()}",
                hostname_hash=_hash_identifier(host),
                asset_criticality="MEDIUM",
                role="LOCAL_WORKSTATION",
                managed_scope="AUTHORIZED_LOCAL",
            ).model_dump(),
        }
        return payload, CollectionPermissionStatus.READ_ONLY, EvidenceProvenance.LOCAL_READ_ONLY_AGENT, [], "OK"

    return _run_collector_safe("device_info", _impl)


def collect_os_info() -> CollectorEnvelope:
    def _impl():
        fam_raw = platform.system().upper()
        fam = fam_raw if fam_raw in ("WINDOWS", "LINUX", "MACOS") else "UNKNOWN"
        info = OSInfo(
            family=fam,  # type: ignore[arg-type]
            version=platform.release(),
            build=platform.version(),
            architecture=platform.machine(),
        )
        return info.model_dump(), CollectionPermissionStatus.READ_ONLY, EvidenceProvenance.OS_TELEMETRY_API, [], "OK"

    return _run_collector_safe("os_info", _impl)


def collect_processes(max_items: int = 250) -> CollectorEnvelope:
    def _impl():
        conn_counts: dict[int, int] = {}
        try:
            for c in psutil.net_connections(kind="inet"):
                if c.pid:
                    conn_counts[c.pid] = conn_counts.get(c.pid, 0) + 1
        except (psutil.AccessDenied, PermissionError, OSError):
            pass

        items: list[dict[str, Any]] = []
        missing: list[str] = []
        attrs = ["pid", "ppid", "name", "status", "create_time", "num_threads", "memory_info", "cpu_percent"]
        for proc in psutil.process_iter(attrs=attrs, ad_value=None):
            if len(items) >= max_items:
                missing.append("process_list_truncated_to_limit")
                break
            info = proc.info or {}
            pid = int(info.get("pid") or 0)
            mem_info = info.get("memory_info")
            mem_mb = round(mem_info.rss / (1024 ** 2), 2) if mem_info else None
            cpu_pct = info.get("cpu_percent")
            if cpu_pct is not None:
                cpu_pct = min(100.0, max(0.0, float(cpu_pct)))
            meta = ProcessMetadata(
                pid=max(0, pid),
                ppid=info.get("ppid") if (info.get("ppid") is None or int(info["ppid"]) >= 0) else None,
                name=str(info.get("name") or "unknown")[:256],
                signed=None,
                integrity_level="UNKNOWN",
                cpu_pct=cpu_pct,
                memory_mb=mem_mb,
            ).model_dump()
            meta.update({
                "status": str(info.get("status") or "unknown"),
                "create_time": info.get("create_time"),
                "num_threads": info.get("num_threads"),
                "connection_count": conn_counts.get(pid, 0),
                "signature_status": "UNAVAILABLE_READ_ONLY",
            })
            items.append(meta)
        return items, CollectionPermissionStatus.READ_ONLY, EvidenceProvenance.OS_TELEMETRY_API, missing, "OK"

    return _run_collector_safe("processes", _impl)


def collect_services(max_items: int = 200) -> CollectorEnvelope:
    def _impl():
        if not hasattr(psutil, "win_service_iter"):
            return [], CollectionPermissionStatus.NOT_CONFIGURED, EvidenceProvenance.OS_TELEMETRY_API, ["non_windows_os"], "UNAVAILABLE"
        items: list[dict[str, Any]] = []
        missing: list[str] = []
        for svc in psutil.win_service_iter():
            if len(items) >= max_items:
                missing.append("service_list_truncated_to_limit")
                break
            try:
                d = svc.as_dict()
                st_raw = str(d.get("status") or "").upper()
                st = st_raw if st_raw in ("RUNNING", "STOPPED") else "UNKNOWN"
                start_raw = str(d.get("start_type") or "").upper()
                start_t = start_raw if start_raw in ("AUTOMATIC", "MANUAL", "DISABLED") else "UNKNOWN"
                sh = ServiceHealth(service_name=str(d.get("name") or "unknown")[:128], status=st, start_type=start_t).model_dump()  # type: ignore[arg-type]
                sh.update({"display_name": str(d.get("display_name") or "")[:200], "pid": d.get("pid")})
                items.append(sh)
            except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                continue
        return items, CollectionPermissionStatus.READ_ONLY, EvidenceProvenance.OS_TELEMETRY_API, missing, "OK"

    return _run_collector_safe("services", _impl)


def collect_resources() -> CollectorEnvelope:
    def _impl():
        vm = psutil.virtual_memory()
        swap = psutil.swap_memory()
        cpu_pct = float(psutil.cpu_percent(interval=0.05))
        disk_c = psutil.disk_usage("C:\\") if Path("C:\\").exists() else None
        disk_d = psutil.disk_usage("D:\\") if Path("D:\\").exists() else None
        dio = psutil.disk_io_counters()
        nio = psutil.net_io_counters()
        batt = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
        missing: list[str] = []

        gpu_info: dict[str, Any] = {"available": False}
        if shutil.which("nvidia-smi"):
            try:
                r = subprocess.run(
                    ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=3, check=False,
                )
                if r.returncode == 0 and r.stdout.strip():
                    parts = [p.strip() for p in r.stdout.strip().splitlines()[0].split(",")]
                    if len(parts) >= 4:
                        gpu_info = {
                            "available": True,
                            "util_pct": float(parts[0]),
                            "temp_c": float(parts[1]),
                            "mem_used_mb": float(parts[2]),
                            "mem_total_mb": float(parts[3]),
                        }
            except Exception:
                missing.append("gpu_query_failed")
        else:
            missing.append("gpu_unavailable")

        schema_res = ResourceUtilization(
            cpu_percent=min(100.0, max(0.0, cpu_pct)),
            ram_used_percent=min(100.0, max(0.0, float(vm.percent))),
            ram_available_gb=round(vm.available / (1024 ** 3), 2),
            disk_c_free_gb=round(disk_c.free / (1024 ** 3), 2) if disk_c else None,
            disk_d_free_gb=round(disk_d.free / (1024 ** 3), 2) if disk_d else None,
        ).model_dump()
        schema_res.update({
            "ram_total_gb": round(vm.total / (1024 ** 3), 2),
            "swap_percent": round(float(swap.percent), 2),
            "disk_c_percent": round(float(disk_c.percent), 2) if disk_c else None,
            "disk_d_percent": round(float(disk_d.percent), 2) if disk_d else None,
            "disk_read_bytes": int(dio.read_bytes) if dio else None,
            "disk_write_bytes": int(dio.write_bytes) if dio else None,
            "net_bytes_sent": int(nio.bytes_sent) if nio else None,
            "net_bytes_recv": int(nio.bytes_recv) if nio else None,
            "uptime_seconds": round(max(0.0, time.time() - psutil.boot_time()), 1),
            "battery_percent": round(float(batt.percent), 1) if batt else None,
            "power_plugged": bool(batt.power_plugged) if batt else None,
            "gpu": gpu_info,
        })
        return schema_res, CollectionPermissionStatus.READ_ONLY, EvidenceProvenance.OS_TELEMETRY_API, missing, "OK"

    return _run_collector_safe("resources", _impl)


def collect_network_connections(max_items: int = 250) -> CollectorEnvelope:
    def _impl():
        items: list[dict[str, Any]] = []
        missing: list[str] = []
        for c in psutil.net_connections(kind="inet"):
            if len(items) >= max_items:
                missing.append("connections_truncated_to_limit")
                break
            proto = "TCP" if c.type == socket.SOCK_STREAM else ("UDP" if c.type == socket.SOCK_DGRAM else "OTHER")
            l_ip = c.laddr.ip if c.laddr else ""
            l_port = int(c.laddr.port) if c.laddr else 0
            r_ip = c.raddr.ip if c.raddr else ""
            r_port = int(c.raddr.port) if c.raddr else 0
            direction = "LOOPBACK" if (l_ip.startswith("127.") or r_ip.startswith("127.") or l_ip == "::1") else ("OUTBOUND" if r_ip else "UNKNOWN")
            row = NetworkConnectionMeta(
                protocol=proto,  # type: ignore[arg-type]
                local_port=max(0, min(65535, l_port)),
                remote_port=max(0, min(65535, r_port)),
                state=str(c.status or "UNKNOWN")[:32],
                direction=direction,  # type: ignore[arg-type]
                pid=c.pid if (c.pid is None or c.pid >= 0) else None,
            ).model_dump()
            row.update({"local_ip": l_ip, "remote_ip": r_ip, "observed_ts": time.time()})
            items.append(row)
        return items, CollectionPermissionStatus.READ_ONLY, EvidenceProvenance.OS_TELEMETRY_API, missing, "OK"

    return _run_collector_safe("network_connections", _impl)


def collect_installed_software(max_items: int = 150) -> CollectorEnvelope:
    def _impl():
        items: list[dict[str, Any]] = []
        for dist in importlib.metadata.distributions():
            if len(items) >= max_items:
                break
            name = dist.metadata.get("Name") or "unknown"
            items.append(InstalledSoftwareMeta(
                name=str(name)[:256],
                version=str(dist.version or "UNKNOWN")[:128],
                publisher="Python Environment",
                ecosystem="PYTHON",
            ).model_dump())
        return items, CollectionPermissionStatus.READ_ONLY, EvidenceProvenance.LOCAL_READ_ONLY_AGENT, ["os_registry_uninstall_deferred"], "OK"

    return _run_collector_safe("installed_software", _impl)


def collect_antivirus_posture() -> CollectorEnvelope:
    def _impl():
        if platform.system().lower() != "windows":
            return {"posture": "UNAVAILABLE", "provider": "UNKNOWN"}, CollectionPermissionStatus.NOT_CONFIGURED, EvidenceProvenance.OS_TELEMETRY_API, ["non_windows_os"], "UNAVAILABLE"
        wd_running = None
        try:
            svc = psutil.win_service_get("WinDefend")
            wd_running = str(svc.status()).lower() == "running"
        except Exception:
            pass

        cmd = [
            "powershell", "-NoProfile", "-Command",
            "Get-MpComputerStatus | Select-Object AntivirusEnabled,RealTimeProtectionEnabled,AMServiceEnabled,AntivirusSignatureVersion,AntivirusSignatureAge | ConvertTo-Json -Compress",
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=False)
            if r.returncode == 0 and r.stdout.strip().startswith("{"):
                parsed = json.loads(r.stdout.strip())
                av_en = parsed.get("AntivirusEnabled")
                rt_en = parsed.get("RealTimeProtectionEnabled")
                sig_age = parsed.get("AntivirusSignatureAge")
                posture = "HEALTHY" if (av_en and rt_en) else ("DISABLED" if av_en is False else "DEGRADED")
                av = AntivirusStatus(
                    engine_name="Microsoft Defender Antivirus",
                    enabled=bool(av_en) if av_en is not None else wd_running,
                    real_time_protection=bool(rt_en) if rt_en is not None else None,
                    definitions_age_hours=(float(sig_age) * 24.0) if isinstance(sig_age, (int, float)) else None,
                ).model_dump()
                av.update({"posture": posture, "signature_version": parsed.get("AntivirusSignatureVersion")})
                return av, CollectionPermissionStatus.READ_ONLY, EvidenceProvenance.OS_TELEMETRY_API, [], "OK"
        except Exception:
            pass

        posture = "HEALTHY" if wd_running else ("DISABLED" if wd_running is False else "UNKNOWN")
        av = AntivirusStatus(engine_name="Microsoft Defender Antivirus", enabled=wd_running).model_dump()
        av.update({"posture": posture, "signature_version": None})
        return av, CollectionPermissionStatus.PARTIAL, EvidenceProvenance.OS_TELEMETRY_API, ["mp_computer_status_unavailable"], "DEGRADED"

    return _run_collector_safe("antivirus_posture", _impl)


def collect_firewall_posture() -> CollectorEnvelope:
    def _impl():
        if platform.system().lower() != "windows":
            return {"posture": "UNAVAILABLE"}, CollectionPermissionStatus.NOT_CONFIGURED, EvidenceProvenance.OS_TELEMETRY_API, ["non_windows_os"], "UNAVAILABLE"
        fw_running = None
        try:
            svc = psutil.win_service_get("mpssvc")
            fw_running = str(svc.status()).lower() == "running"
        except Exception:
            pass
        cmd = [
            "powershell", "-NoProfile", "-Command",
            "Get-NetFirewallProfile | Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction | ConvertTo-Json -Compress",
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=False)
            if r.returncode == 0 and r.stdout.strip():
                raw = json.loads(r.stdout.strip())
                profiles = raw if isinstance(raw, list) else [raw]
                all_on = all(bool(p.get("Enabled")) for p in profiles)
                any_on = any(bool(p.get("Enabled")) for p in profiles)
                posture = "HEALTHY" if all_on else ("DEGRADED" if any_on else "DISABLED")
                fw = FirewallStatus(
                    engine_name="Windows Defender Firewall",
                    enabled=any_on,
                    default_inbound_policy="BLOCK" if all("Block" in str(p.get("DefaultInboundAction", "")) for p in profiles) else "UNKNOWN",
                ).model_dump()
                fw.update({"posture": posture, "profiles": profiles})
                return fw, CollectionPermissionStatus.READ_ONLY, EvidenceProvenance.OS_TELEMETRY_API, [], "OK"
        except Exception:
            pass
        fw = FirewallStatus(engine_name="Windows Defender Firewall", enabled=fw_running).model_dump()
        fw.update({"posture": "HEALTHY" if fw_running else "UNKNOWN", "profiles": []})
        return fw, CollectionPermissionStatus.PARTIAL, EvidenceProvenance.OS_TELEMETRY_API, ["firewall_profiles_unavailable"], "DEGRADED"

    return _run_collector_safe("firewall_posture", _impl)


def collect_security_events(max_items: int = 20) -> CollectorEnvelope:
    def _impl():
        if platform.system().lower() != "windows":
            return [], CollectionPermissionStatus.NOT_CONFIGURED, EvidenceProvenance.WINDOWS_SECURITY_EVENTLOG, ["non_windows_os"], "UNAVAILABLE"
        cmd = [
            "powershell", "-NoProfile", "-Command",
            f"Get-WinEvent -LogName System -MaxEvents {int(min(max_items, 30))} -ErrorAction Stop | Select-Object Id,LevelDisplayName,ProviderName,TimeCreated | ConvertTo-Json -Compress",
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=False)
            if r.returncode != 0:
                return [], CollectionPermissionStatus.DENIED, EvidenceProvenance.WINDOWS_SECURITY_EVENTLOG, ["eventlog_access_denied"], "INSUFFICIENT_PERMISSIONS"
            raw = json.loads(r.stdout.strip()) if r.stdout.strip() else []
            rows = raw if isinstance(raw, list) else [raw]
            events: list[dict[str, Any]] = []
            for row in rows:
                lvl = str(row.get("LevelDisplayName") or "Information").upper()
                sev = "HIGH" if "ERROR" in lvl else ("MEDIUM" if "WARN" in lvl else "INFO")
                prov = str(row.get("ProviderName") or "System")[:128]
                eid = str(row.get("Id") or "0")
                ev = SecurityEventMeta(
                    event_id=f"WIN-{eid}",
                    source=prov,
                    severity=sev,  # type: ignore[arg-type]
                    category="SYSTEM_EVENT",
                    summary=f"Windows System event {eid} from {prov} ({lvl})",
                ).model_dump()
                ev["observed_ts"] = time.time()
                events.append(ev)
            return events, CollectionPermissionStatus.READ_ONLY, EvidenceProvenance.WINDOWS_SECURITY_EVENTLOG, ["security_channel_requires_admin"], "OK"
        except Exception:
            return [], CollectionPermissionStatus.PARTIAL, EvidenceProvenance.WINDOWS_SECURITY_EVENTLOG, ["eventlog_unavailable"], "DEGRADED"

    return _run_collector_safe("security_events", _impl)


def evaluate_system_health(resources: dict[str, Any], cpu_warn: float = 85.0, ram_warn: float = 90.0, disk_warn_gb: float = 10.0) -> dict[str, Any]:
    findings: list[str] = []
    cpu = resources.get("cpu_percent")
    ram = resources.get("ram_used_percent")
    dc = resources.get("disk_c_free_gb")
    if isinstance(cpu, (int, float)) and cpu >= cpu_warn:
        findings.append(f"High CPU utilization: {cpu:.1f}% (>= {cpu_warn:.0f}%)")
    if isinstance(ram, (int, float)) and ram >= ram_warn:
        findings.append(f"High RAM utilization: {ram:.1f}% (>= {ram_warn:.0f}%)")
    if isinstance(dc, (int, float)) and dc < disk_warn_gb:
        findings.append(f"Low C: storage headroom: {dc:.2f} GB (< {disk_warn_gb:.0f} GB)")
    health = "HEALTHY" if not findings else "DEGRADED"
    return {"status": health, "findings": findings, "evaluated_ts": time.time()}


class FileIntegrityMonitor:
    """Lightweight read-only SHA-256 File Integrity Monitor with strict scope bounds."""

    def __init__(self, max_files_per_root: int = 500) -> None:
        self.max_files_per_root = max_files_per_root
        self._roots: dict[str, Path] = {}
        self._baselines: dict[str, dict[str, dict[str, Any]]] = {}

    def register_root(self, root_path: str | Path) -> str:
        resolved = Path(root_path).resolve()
        if not resolved.is_dir():
            raise ValueError(f"Authorized FIM directory does not exist: {root_path}")
        if resolved == Path(resolved.anchor):
            raise ValueError("Refusing to monitor an entire root drive.")
        root_key = str(resolved)
        self._roots[root_key] = resolved
        self._baselines[root_key] = self._snapshot_root(resolved)
        return root_key

    def list_roots(self) -> list[dict[str, Any]]:
        return [
            {"root_path": k, "baseline_file_count": len(self._baselines.get(k, {}))}
            for k in sorted(self._roots.keys())
        ]

    def _is_excluded(self, p: Path) -> bool:
        if any(part in EXCLUDED_FIM_PARTS for part in p.parts):
            return True
        if p.suffix.lower() in EXCLUDED_FIM_SUFFIXES:
            return True
        return False

    def _snapshot_root(self, root: Path) -> dict[str, dict[str, Any]]:
        snap: dict[str, dict[str, Any]] = {}
        count = 0
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            dirnames[:] = [d for d in dirnames if d not in EXCLUDED_FIM_PARTS and not (Path(dirpath) / d).is_symlink()]
            for fn in filenames:
                if count >= self.max_files_per_root:
                    return snap
                fp = Path(dirpath) / fn
                if fp.is_symlink() or self._is_excluded(fp):
                    continue
                try:
                    resolved_fp = fp.resolve()
                    resolved_fp.relative_to(root)  # Strict scope-escape prevention
                    st = resolved_fp.stat()
                    h = hashlib.sha256()
                    with resolved_fp.open("rb") as f:
                        for chunk in iter(lambda: f.read(65536), b""):
                            h.update(chunk)
                    rel = str(resolved_fp.relative_to(root)).replace("\\", "/")
                    snap[rel] = {"sha256": h.hexdigest(), "size": int(st.st_size), "mtime": float(st.st_mtime)}
                    count += 1
                except Exception:
                    continue
        return snap

    def scan_all(self) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        for root_key, root in self._roots.items():
            prev = self._baselines.get(root_key, {})
            curr = self._snapshot_root(root)
            for rel, meta in curr.items():
                if rel not in prev:
                    ev = FileIntegrityEvent(
                        path_ref=rel, event_type="CREATED", observed_sha256=meta["sha256"], severity="LOW"
                    ).model_dump()
                    ev.update({"event_id": f"FIM-{uuid.uuid4().hex[:8].upper()}", "root_path": root_key, "size": meta["size"], "observed_ts": time.time()})
                    events.append(ev)
                elif meta["sha256"] != prev[rel]["sha256"]:
                    ev = FileIntegrityEvent(
                        path_ref=rel, event_type="MODIFIED",
                        expected_sha256=prev[rel]["sha256"], observed_sha256=meta["sha256"], severity="MEDIUM"
                    ).model_dump()
                    ev.update({"event_id": f"FIM-{uuid.uuid4().hex[:8].upper()}", "root_path": root_key, "size": meta["size"], "observed_ts": time.time()})
                    events.append(ev)
            for rel, old_meta in prev.items():
                if rel not in curr:
                    ev = FileIntegrityEvent(
                        path_ref=rel, event_type="DELETED", expected_sha256=old_meta["sha256"], severity="MEDIUM"
                    ).model_dump()
                    ev.update({"event_id": f"FIM-{uuid.uuid4().hex[:8].upper()}", "root_path": root_key, "observed_ts": time.time()})
                    events.append(ev)
            self._baselines[root_key] = curr
        return events
