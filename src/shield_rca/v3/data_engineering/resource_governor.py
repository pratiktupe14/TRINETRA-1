"""Resource-aware execution governor for Phase 9.0E background worker.

Enforces RAM, C:/D: disk headroom, CPU, temp/output estimate, and single-worker concurrency.
Supports dependency-injected snapshot provider for controlled unit tests WITHOUT disabling
production resource guards.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from typing import Any, Callable

import psutil


@dataclass(frozen=True)
class ResourceThresholds:
    min_avail_ram_gb: float = 0.75
    min_c_free_gb: float = 1.0
    min_d_free_gb: float = 5.0
    max_cpu_pct: float = 95.0
    max_workers: int = 1


@dataclass
class ResourceSnapshot:
    avail_ram_gb: float
    total_ram_gb: float
    c_free_gb: float
    d_free_gb: float
    cpu_pct: float
    active_workers: int = 0


@dataclass
class AdmissionDecision:
    allowed: bool
    status: str  # "ALLOWED" | "RESOURCE_BLOCKED"
    reasons: list[str] = field(default_factory=list)
    snapshot: dict[str, Any] = field(default_factory=dict)


def capture_live_snapshot(active_workers: int = 0) -> ResourceSnapshot:
    vm = psutil.virtual_memory()
    c_free = shutil.disk_usage("C:/").free / 1e9
    d_free = shutil.disk_usage("D:/").free / 1e9
    cpu = psutil.cpu_percent(interval=0.05)
    return ResourceSnapshot(
        avail_ram_gb=round(vm.available / 1e9, 3),
        total_ram_gb=round(vm.total / 1e9, 3),
        c_free_gb=round(c_free, 3),
        d_free_gb=round(d_free, 3),
        cpu_pct=round(cpu, 2),
        active_workers=active_workers,
    )


class ResourceGovernor:
    def __init__(
        self,
        thresholds: ResourceThresholds | None = None,
        snapshot_fn: Callable[[int], ResourceSnapshot] | None = None,
    ):
        self.thresholds = thresholds or ResourceThresholds()
        self._snapshot_fn = snapshot_fn or capture_live_snapshot

    def evaluate(
        self,
        *,
        active_workers: int = 0,
        est_temp_mb: float = 32.0,
        est_output_mb: float = 16.0,
    ) -> AdmissionDecision:
        snap = self._snapshot_fn(active_workers)
        reasons: list[str] = []
        est_d_need_gb = (est_temp_mb + est_output_mb) / 1024.0

        if snap.avail_ram_gb < self.thresholds.min_avail_ram_gb:
            reasons.append(f"LOW_RAM: {snap.avail_ram_gb:.2f}GB < {self.thresholds.min_avail_ram_gb:.2f}GB")
        if snap.c_free_gb < self.thresholds.min_c_free_gb:
            reasons.append(f"LOW_C_STORAGE: {snap.c_free_gb:.2f}GB < {self.thresholds.min_c_free_gb:.2f}GB")
        if snap.d_free_gb < (self.thresholds.min_d_free_gb + est_d_need_gb):
            reasons.append(f"LOW_D_STORAGE: {snap.d_free_gb:.2f}GB < {self.thresholds.min_d_free_gb + est_d_need_gb:.2f}GB")
        if snap.cpu_pct > self.thresholds.max_cpu_pct:
            reasons.append(f"HIGH_CPU: {snap.cpu_pct:.1f}% > {self.thresholds.max_cpu_pct:.1f}%")
        if snap.active_workers >= self.thresholds.max_workers:
            reasons.append(f"MAX_WORKERS_REACHED: {snap.active_workers} >= {self.thresholds.max_workers}")

        return AdmissionDecision(
            allowed=len(reasons) == 0,
            status="ALLOWED" if not reasons else "RESOURCE_BLOCKED",
            reasons=reasons,
            snapshot={
                "avail_ram_gb": snap.avail_ram_gb,
                "total_ram_gb": snap.total_ram_gb,
                "c_free_gb": snap.c_free_gb,
                "d_free_gb": snap.d_free_gb,
                "cpu_pct": snap.cpu_pct,
                "active_workers": snap.active_workers,
                "est_temp_mb": est_temp_mb,
                "est_output_mb": est_output_mb,
                "max_workers": self.thresholds.max_workers,
            },
        )
