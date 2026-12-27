"""TRINETRA Phase 6.1.2 Mandatory Resource Preflight & D: Drive Safety Guard.

Monitors host RAM, C: system disk headroom, D: research disk headroom, and CUDA VRAM
before and during chunked streaming preprocessing. Enforces process-local D: cache
redirection and stops cleanly with checkpoint persistence if host resources drop below
safe operational thresholds.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil


@dataclass(frozen=True, slots=True)
class ResourceThresholds:
    """Safety thresholds governing large-scale Phase 6.1.2 preprocessing."""

    min_c_free_gb: float = 15.0
    min_ram_avail_gb: float = 4.0
    min_d_free_gb: float = 15.0
    min_vram_free_mb: float = 1024.0
    initial_chunksize: int = 50_000
    min_chunksize: int = 5_000


def redirect_caches_to_d(cache_root: Path | str = Path(r"D:\TRINETRA")) -> dict[str, str]:
    """Bind process-local temp, ML, PyTorch, and NVIDIA/CUDA caches strictly onto D:."""
    root = Path(cache_root)
    dirs = {
        "TMP": root / "tmp",
        "TEMP": root / "tmp",
        "TRINETRA_TEMP_DIR": root / "tmp",
        "JOBLIB_TEMP_FOLDER": root / "tmp",
        "PIP_CACHE_DIR": root / "pip_cache",
        "TORCH_HOME": root / "torch_cache",
        "TORCH_EXTENSIONS_DIR": root / "torch_extensions",
        "TORCHINDUCTOR_CACHE_DIR": root / "torch_inductor",
        "TRITON_CACHE_DIR": root / "triton_cache",
        "CUDA_CACHE_PATH": root / "cuda_cache",
        "MPLCONFIGDIR": root / "mpl_cache",
    }
    for p in set(dirs.values()):
        p.mkdir(parents=True, exist_ok=True)

    mapping = {k: str(v) for k, v in dirs.items()}
    mapping.update({
        "CUDA_CACHE_MAXSIZE": "2147483648",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "PYTORCH_CUDA_ALLOC_CONF": "max_split_size_mb:32",
    })
    for key, val in mapping.items():
        os.environ[key] = val
    return mapping


def estimate_preprocessing_storage_gb() -> dict[str, Any]:
    """Estimate peak D: memmap storage using base-state + sequence-index layout.

    Storing contiguous [N, D] base states + observability masks with lazy index
    references avoids duplicating overlapping [N, T=8, D] tensors (8x savings).
    """
    cic17_win_gb = (283_063 * 280 * 4 * 2) / 1e9  # states + masks float32
    cic18_win_gb = (1_623_294 * 280 * 4 * 2) / 1e9
    cic18_bins_gb = (50_000 * 280 * 4 * 2) / 1e9
    ctu13_bins65_gb = (45_000 * 65 * 4 * 2) / 1e9
    ctu13_flow31_gb = (19_976_700 * 31 * 4 * 2) / 1e9
    index_and_staging_gb = 1.50

    compact_total = cic17_win_gb + cic18_win_gb + cic18_bins_gb + ctu13_bins65_gb + index_and_staging_gb
    with_flow31_total = compact_total + ctu13_flow31_gb
    dense_naive_no_index_gb = (1_956_357 * 8 * 280 * 4) / 1e9  # Avoided by index layout

    return {
        "domain_a_cic17_280d_memmap_gb": round(cic17_win_gb, 3),
        "domain_a_cic18_w20_280d_memmap_gb": round(cic18_win_gb, 3),
        "domain_a_cic18_30sbins_280d_memmap_gb": round(cic18_bins_gb, 3),
        "domain_b_ctu13_65d_bins_memmap_gb": round(ctu13_bins65_gb, 4),
        "domain_b_ctu13_31d_flow_optional_gb": round(ctu13_flow31_gb, 3),
        "metadata_indices_staging_gb": index_and_staging_gb,
        "recommended_compact_peak_d_gb": round(compact_total, 2),
        "full_with_flow31_peak_d_gb": round(with_flow31_total, 2),
        "avoided_dense_t8_window_duplication_gb": round(dense_naive_no_index_gb, 2),
    }


def _drive_stats(drive_path: str) -> dict[str, float]:
    """Return total, used, and free GB for a drive root if mounted."""
    p = Path(drive_path)
    if not p.exists():
        return {"total_gb": 0.0, "used_gb": 0.0, "free_gb": 0.0}
    usage = shutil.disk_usage(p)
    return {
        "total_gb": round(usage.total / (1024**3), 2),
        "used_gb": round(usage.used / (1024**3), 2),
        "free_gb": round(usage.free / (1024**3), 2),
    }


def check_resource_preflight(
    thresholds: ResourceThresholds | None = None,
    *,
    cache_root: Path | str = Path(r"D:\TRINETRA"),
    require_c_drive_headroom: bool = True,
) -> dict[str, Any]:
    """Execute mandatory hardware, disk, RAM, and VRAM preflight assessment."""
    cfg = thresholds or ResourceThresholds()
    cache_map = redirect_caches_to_d(cache_root)

    vm = psutil.virtual_memory()
    sm = psutil.swap_memory()
    c_stats = _drive_stats("C:\\")
    d_stats = _drive_stats("D:\\")

    ram_total_gb = round(vm.total / (1024**3), 2)
    ram_avail_gb = round(vm.available / (1024**3), 2)
    swap_free_gb = round(sm.free / (1024**3), 2)

    gpu_info: dict[str, Any] = {"cuda_available": False, "vram_free_mb": 0.0, "device_name": "CPU_ONLY"}
    try:
        import torch

        if torch.cuda.is_available():
            free_b, total_b = torch.cuda.mem_get_info(0)
            gpu_info = {
                "cuda_available": True,
                "device_name": torch.cuda.get_device_name(0),
                "vram_free_mb": round(free_b / (1024**2), 1),
                "vram_total_mb": round(total_b / (1024**2), 1),
            }
    except Exception as exc:
        gpu_info["probe_error"] = str(exc)

    blocked_reasons: list[str] = []
    if require_c_drive_headroom and c_stats["free_gb"] < cfg.min_c_free_gb:
        blocked_reasons.append(
            f"C: drive free space {c_stats['free_gb']:.2f} GB < required target {cfg.min_c_free_gb:.1f} GB"
        )
    if ram_avail_gb < cfg.min_ram_avail_gb:
        blocked_reasons.append(
            f"Available system RAM {ram_avail_gb:.2f} GB < required target {cfg.min_ram_avail_gb:.1f} GB"
        )
    if d_stats["free_gb"] < cfg.min_d_free_gb:
        blocked_reasons.append(
            f"D: drive free space {d_stats['free_gb']:.2f} GB < required minimum {cfg.min_d_free_gb:.1f} GB"
        )

    storage_est = estimate_preprocessing_storage_gb()
    return {
        "phase": "6.1.2",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "thresholds": asdict(cfg),
        "c_drive": c_stats,
        "d_drive": d_stats,
        "memory": {
            "ram_total_gb": ram_total_gb,
            "ram_available_gb": ram_avail_gb,
            "ram_used_pct": round(float(vm.percent), 1),
            "swap_free_gb": swap_free_gb,
        },
        "gpu": gpu_info,
        "storage_estimate_d": storage_est,
        "cache_redirection": cache_map,
        "large_scale_allowed": len(blocked_reasons) == 0,
        "bounded_smoke_validation_safe": d_stats["free_gb"] >= 10.0 and ram_avail_gb >= 0.75,
        "blocked_reasons": blocked_reasons,
        "status": "PASS" if len(blocked_reasons) == 0 else "BLOCKED_FOR_FULL_39M_MATERIALIZATION",
    }


class ResourceMonitor:
    """Runtime guard checked between streaming chunks and epochs to prevent OOM or C: exhaustion."""

    def __init__(
        self,
        thresholds: ResourceThresholds | None = None,
        *,
        enforce_c_drive: bool = True,
        min_runtime_ram_gb: float = 0.75,
        min_runtime_c_gb: float = 1.5,
        min_runtime_d_gb: float = 10.0,
    ) -> None:
        self.thresholds = thresholds or ResourceThresholds()
        self.enforce_c_drive = enforce_c_drive
        self.min_runtime_ram_gb = float(min_runtime_ram_gb)
        self.min_runtime_c_gb = float(min_runtime_c_gb)
        self.min_runtime_d_gb = float(min_runtime_d_gb)
        self.current_chunksize = int(self.thresholds.initial_chunksize)
        self.baseline_c_free_gb = _drive_stats("C:\\")["free_gb"]
        self.baseline_d_free_gb = _drive_stats("D:\\")["free_gb"]
        self.events: list[dict[str, Any]] = []

    def adapt_chunksize(self) -> int:
        """Adapt streaming chunksize smoothly based on live available physical RAM."""
        avail_gb = psutil.virtual_memory().available / (1024**3)
        prev = self.current_chunksize
        if avail_gb < 1.0:
            self.current_chunksize = max(self.thresholds.min_chunksize, 5_000)
        elif avail_gb < 2.0:
            self.current_chunksize = max(self.thresholds.min_chunksize, 10_000)
        elif avail_gb < self.thresholds.min_ram_avail_gb:
            self.current_chunksize = max(self.thresholds.min_chunksize, min(prev, 25_000))
        if self.current_chunksize != prev:
            self.events.append({
                "event": "CHUNKSIZE_ADAPTED",
                "avail_ram_gb": round(avail_gb, 2),
                "old_chunksize": prev,
                "new_chunksize": self.current_chunksize,
            })
        return self.current_chunksize

    def measure_drive_deltas_mb(self) -> dict[str, float]:
        """Measure C: and D: used-space delta relative to monitor initialization."""
        c_now = _drive_stats("C:\\")["free_gb"]
        d_now = _drive_stats("D:\\")["free_gb"]
        return {
            "c_free_gb": c_now,
            "d_free_gb": d_now,
            "c_consumption_delta_mb": round((self.baseline_c_free_gb - c_now) * 1024.0, 2),
            "d_consumption_delta_mb": round((self.baseline_d_free_gb - d_now) * 1024.0, 2),
        }

    def check_safe(self, *, full_corpus_mode: bool = True) -> tuple[bool, str]:
        """Verify whether continued streaming or training is safe under host headroom."""
        avail_gb = psutil.virtual_memory().available / (1024**3)
        c_free_gb = _drive_stats("C:\\")["free_gb"]
        d_free_gb = _drive_stats("D:\\")["free_gb"]

        if d_free_gb < self.min_runtime_d_gb:
            return False, f"D: free space critically low ({d_free_gb:.2f} GB < {self.min_runtime_d_gb:.1f} GB)"
        if full_corpus_mode:
            if self.enforce_c_drive and c_free_gb < self.thresholds.min_c_free_gb:
                return False, f"C: free space {c_free_gb:.2f} GB < {self.thresholds.min_c_free_gb:.1f} GB full-corpus floor"
            if avail_gb < self.thresholds.min_ram_avail_gb:
                return False, f"Available RAM {avail_gb:.2f} GB < {self.thresholds.min_ram_avail_gb:.1f} GB full-corpus floor"
        else:
            if self.enforce_c_drive and c_free_gb < self.min_runtime_c_gb:
                return False, f"C: free space {c_free_gb:.2f} GB < {self.min_runtime_c_gb:.2f} GB emergency floor"
            if avail_gb < self.min_runtime_ram_gb:
                return False, f"Available RAM {avail_gb:.2f} GB < {self.min_runtime_ram_gb:.2f} GB emergency floor"
        return True, "OK"
