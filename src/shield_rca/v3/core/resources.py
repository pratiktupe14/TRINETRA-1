"""Lightweight, cached resource monitoring & workload readiness engine (Phase 9.0B).

Does NOT import PyTorch or initialize CUDA on startup. Uses stdlib + psutil (when
present) + bounded `nvidia-smi` query with graceful fallback. Never kills processes
or modifies OS settings.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from shield_rca.v3.core.config import V3Config


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _safe_disk_free_gb(path: Path | None) -> float | None:
    if path is None:
        return None
    probe = path if path.exists() else path.parent
    try:
        if probe.exists():
            return round(shutil.disk_usage(probe).free / (1024**3), 2)
    except OSError:
        pass
    return None


def _system_drive_root() -> Path:
    if platform.system().lower() == "windows":
        return Path(os.environ.get("SystemDrive", "C:") + "\\")
    return Path("/")


@dataclass(frozen=True)
class WorkloadProfile:
    profile_id: str
    min_free_ram_gb: float
    min_system_disk_gb: float
    min_dataset_disk_gb: float
    requires_gpu: bool = False
    requires_virtualization: bool = False
    description: str = ""


WORKLOAD_PROFILES: dict[str, WorkloadProfile] = {
    "LIGHTWEIGHT_DEVELOPMENT": WorkloadProfile("LIGHTWEIGHT_DEVELOPMENT", 0.5, 1.0, 0.0, False, False, "Config, registry, API metadata reads."),
    "DATASET_DISCOVERY": WorkloadProfile("DATASET_DISCOVERY", 1.0, 2.0, 0.0, False, False, "Bounded recursive file discovery & header checks."),
    "ARCHIVE_VERIFICATION": WorkloadProfile("ARCHIVE_VERIFICATION", 1.5, 2.0, 0.0, False, False, "Sequential streaming SHA-256 / archive CRC."),
    "DATA_PREPROCESSING": WorkloadProfile("DATA_PREPROCESSING", 3.0, 5.0, 15.0, False, False, "Chunked streaming feature extraction."),
    "CPU_MODEL_TRAINING": WorkloadProfile("CPU_MODEL_TRAINING", 4.0, 5.0, 5.0, False, False, "Bounded CPU baseline training."),
    "GPU_MODEL_TRAINING": WorkloadProfile("GPU_MODEL_TRAINING", 4.0, 15.0, 10.0, True, False, "Bounded CUDA training (RTX 3050 6 GB class)."),
    "BROWSER_VALIDATION": WorkloadProfile("BROWSER_VALIDATION", 3.0, 2.0, 0.0, False, False, "Sequential single-tab headless Playwright."),
    "ISOLATED_VM_LAB": WorkloadProfile("ISOLATED_VM_LAB", 8.0, 10.0, 40.0, False, True, "Host-only guest VM isolation laboratory."),
    "MULTI_ENDPOINT_LAB": WorkloadProfile("MULTI_ENDPOINT_LAB", 16.0, 15.0, 60.0, False, True, "Multi-endpoint lab host."),
}


class V3ResourceManager:
    """Thread-safe, TTL-cached resource monitor with hysteresis anti-flap guard."""

    def __init__(self, config: V3Config):
        self.config = config
        self._lock = threading.Lock()
        self._cached_snapshot: dict[str, Any] | None = None
        self._cached_at: float = 0.0
        self._last_decisions: dict[str, tuple[str, float]] = {}
        self._hysteresis_s: float = 5.0
        self._active_jobs_fn = lambda: 0
        self._queue_len_fn = lambda: 0

    def bind_job_counters(self, active_fn, queue_fn) -> None:
        self._active_jobs_fn = active_fn
        self._queue_len_fn = queue_fn

    def _measure_ram_cpu(self) -> dict[str, Any]:
        info: dict[str, Any] = {
            "total_ram_gb": None,
            "available_ram_gb": None,
            "ram_percent": None,
            "cpu_percent": None,
            "physical_cores": None,
            "logical_cores": os.cpu_count(),
            "process_rss_mb": None,
            "virtualization_enabled": None,
            "provider": "stdlib_fallback",
        }
        try:
            import psutil  # type: ignore

            vm = psutil.virtual_memory()
            info.update(
                {
                    "total_ram_gb": round(vm.total / (1024**3), 2),
                    "available_ram_gb": round(vm.available / (1024**3), 2),
                    "ram_percent": round(vm.percent, 1),
                    "cpu_percent": round(psutil.cpu_percent(interval=None), 1),
                    "physical_cores": psutil.cpu_count(logical=False),
                    "logical_cores": psutil.cpu_count(logical=True),
                    "process_rss_mb": round(psutil.Process(os.getpid()).memory_info().rss / (1024**2), 2),
                    "provider": "psutil",
                }
            )
        except Exception:
            pass
        return info

    def _measure_gpu(self) -> dict[str, Any]:
        smi = shutil.which("nvidia-smi")
        if not smi:
            return {"available": False, "cuda_available": None, "status": "UNAVAILABLE", "reason": "nvidia-smi not found"}
        try:
            r = subprocess.run(
                [smi, "--query-gpu=name,memory.total,memory.used,memory.free,driver_version", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if r.returncode == 0 and r.stdout.strip():
                parts = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
                if len(parts) >= 5:
                    return {
                        "available": True,
                        "name": parts[0],
                        "memory_total_mb": int(float(parts[1])),
                        "memory_used_mb": int(float(parts[2])),
                        "memory_free_mb": int(float(parts[3])),
                        "driver_version": parts[4],
                        "cuda_available": True,
                        "status": "AVAILABLE",
                    }
        except Exception as exc:
            return {"available": False, "cuda_available": None, "status": "UNKNOWN", "reason": str(exc)[:120]}
        return {"available": False, "cuda_available": False, "status": "UNAVAILABLE", "reason": "No GPU reported"}

    def get_snapshot(self, *, force_refresh: bool = False) -> dict[str, Any]:
        ttl = max(1, int(self.config.resource_cache_ttl_s))
        now = time.monotonic()
        with self._lock:
            if not force_refresh and self._cached_snapshot is not None and (now - self._cached_at) < ttl:
                return dict(self._cached_snapshot)

        rc = self._measure_ram_cpu()
        gpu = self._measure_gpu()
        sys_free = _safe_disk_free_gb(_system_drive_root())
        ds_free = _safe_disk_free_gb(self.config.dataset_root)

        snap = {
            "measured_at": _now_iso(),
            **rc,
            "system_drive_free_gb": sys_free,
            "dataset_drive_free_gb": ds_free,
            "gpu": gpu,
            "running_v3_jobs": int(self._active_jobs_fn()),
            "verification_queue_length": int(self._queue_len_fn()),
        }
        with self._lock:
            self._cached_snapshot = snap
            self._cached_at = now
        return dict(snap)

    def evaluate_profile(self, profile_id: str, snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
        pid = profile_id.upper()
        if pid not in WORKLOAD_PROFILES:
            return {
                "profile_id": pid,
                "decision": "UNKNOWN",
                "reason": f"Unknown workload profile: {pid}",
                "recommended_action": "Select a valid workload profile.",
                "measured": {},
                "required": {},
                "measured_at": _now_iso(),
            }
        prof = WORKLOAD_PROFILES[pid]
        snap = snapshot if snapshot is not None else self.get_snapshot()
        avail_ram = snap.get("available_ram_gb")
        sys_disk = snap.get("system_drive_free_gb")
        ds_disk = snap.get("dataset_drive_free_gb")
        gpu_ok = bool((snap.get("gpu") or {}).get("available"))
        virt_ok = snap.get("virtualization_enabled")

        decision = "READY"
        reasons: list[str] = []
        actions: list[str] = []

        if avail_ram is None:
            decision = "UNKNOWN"
            reasons.append("Available RAM could not be measured.")
        elif avail_ram < prof.min_free_ram_gb:
            decision = "BLOCKED_LOW_RAM"
            reasons.append(f"Available RAM {avail_ram:.2f} GB < required {prof.min_free_ram_gb:.2f} GB.")
            actions.append("Close unused applications to free memory.")

        if sys_disk is not None and sys_disk < prof.min_system_disk_gb:
            decision = "BLOCKED_LOW_STORAGE"
            reasons.append(f"System drive free {sys_disk:.2f} GB < required {prof.min_system_disk_gb:.2f} GB.")
            actions.append("Free system drive space before running this workload.")

        if ds_disk is not None and prof.min_dataset_disk_gb > 0 and ds_disk < prof.min_dataset_disk_gb:
            decision = "BLOCKED_LOW_STORAGE"
            reasons.append(f"Dataset drive free {ds_disk:.2f} GB < required {prof.min_dataset_disk_gb:.2f} GB.")
            actions.append("Free space on dataset storage drive.")

        if prof.requires_gpu and not gpu_ok and decision == "READY":
            decision = "BLOCKED_GPU_UNAVAILABLE"
            reasons.append("Compatible GPU / nvidia-smi not available.")
            actions.append("Use CPU fallback profile.")

        if prof.requires_virtualization and virt_ok is False and decision == "READY":
            decision = "BLOCKED_VIRTUALIZATION"
            reasons.append("Hardware virtualization is disabled in firmware.")
            actions.append("Use disposable loopback fixtures or enable virtualization manually in BIOS.")
        elif prof.requires_virtualization and virt_ok is None and decision == "READY":
            decision = "DEGRADED"
            reasons.append("Firmware virtualization state unknown; guest VM readiness unverified.")
            actions.append("Verify virtualization manually before VM lab execution.")

        # Anti-flap hysteresis when recovering from a block
        now = time.monotonic()
        with self._lock:
            prev = self._last_decisions.get(pid)
            if prev and prev[0].startswith("BLOCKED_") and decision == "READY" and (now - prev[1]) < self._hysteresis_s:
                decision = "PAUSED_RESOURCE_GUARD"
                reasons.append("Hysteresis cooldown active after previous resource block.")
            self._last_decisions[pid] = (decision, now)

        return {
            "profile_id": pid,
            "description": prof.description,
            "decision": decision,
            "reason": " ".join(reasons) if reasons else "All measured resource thresholds satisfied.",
            "recommended_action": " ".join(actions) if actions else "Proceed normally.",
            "measured": {
                "available_ram_gb": avail_ram,
                "system_drive_free_gb": sys_disk,
                "dataset_drive_free_gb": ds_disk,
                "gpu_available": gpu_ok,
                "virtualization_enabled": virt_ok,
            },
            "required": {
                "min_free_ram_gb": prof.min_free_ram_gb,
                "min_system_disk_gb": prof.min_system_disk_gb,
                "min_dataset_disk_gb": prof.min_dataset_disk_gb,
                "requires_gpu": prof.requires_gpu,
                "requires_virtualization": prof.requires_virtualization,
            },
            "measured_at": snap.get("measured_at", _now_iso()),
        }

    def evaluate_all_profiles(self, snapshot: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        snap = snapshot if snapshot is not None else self.get_snapshot()
        return [self.evaluate_profile(pid, snap) for pid in WORKLOAD_PROFILES]
