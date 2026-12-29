"""TRINETRA v3.0 Phase 9.12 — Execute AR01-AR40, probe runtimes & persist SQLite WAL."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from shield_rca.v3.application_recovery.config import DEFAULT_DB_PATH, DEFAULT_RESEARCH_ROOT
from shield_rca.v3.application_recovery.contracts import build_application_registry, probe_runtime_compatibility
from shield_rca.v3.application_recovery.experiments_ar01_ar40 import run_ar01_to_ar40
from shield_rca.v3.application_recovery.storage_and_service import ApplicationRecoveryRepository


def main() -> None:
    t0 = time.perf_counter()
    res_root = DEFAULT_RESEARCH_ROOT
    (res_root / "manifests").mkdir(parents=True, exist_ok=True)
    vm = psutil.virtual_memory()
    hw = {"ram_free_gb": round(vm.available / (1024**3), 2), "c_free_gb": round(psutil.disk_usage("C:\\").free / (1024**3), 2), "d_free_gb": round(psutil.disk_usage("D:\\").free / (1024**3), 2)}

    apps = build_application_registry()
    runtimes = probe_runtime_compatibility()
    exp = run_ar01_to_ar40()

    repo = ApplicationRecoveryRepository(DEFAULT_DB_PATH)
    repo.save_apps(apps)
    repo.save_scenarios(exp["scenarios"])

    summary = {
        "phase": "9.12",
        "status": "COMPLETED_WITH_SCIENTIFIC_LIMITATIONS",
        "prereq_status": {"phase_9_10_2": "NOT_SUPPLIED_ABSENT", "phase_9_11": "NOT_SUPPLIED_ABSENT", "svg_start_index": 226},
        "hardware": hw,
        "applications": apps,
        "runtimes": runtimes,
        **exp,
        "db_integrity": repo.integrity_check(),
        "db_counts": repo.get_counts(),
        "total_duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "peak_rss_mb": round(psutil.Process(os.getpid()).memory_info().rss / (1024**2), 2),
    }
    (res_root / "manifests" / "phase9_12_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    Path(r"C:\Users\prati\.gemini\antigravity\brain\417dad7f-df6b-46c9-917d-3cbc8539d668\scratch\phase9_12_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("[9.12 METRICS]", json.dumps(exp["metrics"]), flush=True)
    print(f"[DONE] Phase 9.12 complete in {summary['total_duration_ms']}ms | RSS={summary['peak_rss_mb']}MB | DB={summary['db_integrity']}", flush=True)


if __name__ == "__main__":
    main()
