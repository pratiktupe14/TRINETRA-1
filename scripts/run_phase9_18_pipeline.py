"""Run TRINETRA v3.0 Phase 9.17.1 + Phase 9.18 Pipeline & Save Versioned Manifests."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.model_governance import ModelGovernanceService
from shield_rca.v3.model_governance.experiments_ml01_ml80 import run_ml01_to_ml80
from shield_rca.v3.model_governance.storage_and_service import (
    benchmark_udt_densities,
    reconcile_phase9_17_1_domains,
)


def main() -> int:
    svc = ModelGovernanceService()
    boot = svc.bootstrap_inventory()
    res = run_ml01_to_ml80()
    recon = reconcile_phase9_17_1_domains()
    density = benchmark_udt_densities()
    svc.db.save_experiments(res["scenarios"])
    svc.db.log_audit("PIPELINE_RUN", "pipeline", f"ML01-ML80 passed={res['metrics']['passed']} blocked={res['metrics']['blocked_resource']} failed={res['metrics']['failed']}")
    pq_path = svc.export_experiments_parquet(res["scenarios"])
    res["bootstrap"] = boot
    res["p9_17_1_reconciliation"] = recon
    res["p9_17_1_density_benchmarks"] = density
    res["parquet_path"] = pq_path

    out_dir = svc.research_root / "manifests"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "phase9_18_results.json"
    out_file.write_text(json.dumps(res, indent=2), encoding="utf-8")

    print(json.dumps({
        "manifest": str(out_file),
        "parquet": pq_path,
        "db_integrity": svc.db.integrity_check(),
        "bootstrap": boot,
        "metrics": res["metrics"],
        "density_benchmarks": density,
    }, indent=2))
    return 0 if res["metrics"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
