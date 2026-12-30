"""Run TRINETRA v3.0 Phase 9.18.2 + Phase 9.19 Pipeline & Persist Versioned Evidence."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.validation_lab import ValidationLabService
from shield_rca.v3.validation_lab.config import P9182_RESEARCH_ROOT, P919_RESEARCH_ROOT
from shield_rca.v3.validation_lab.dataset_v2_and_recon import (
    build_40_figure_matrix,
    build_intervention_dataset_v2,
    build_rv_reconciliation,
)
from shield_rca.v3.validation_lab.experiments_lab01_lab80 import run_lab01_to_lab80


def main() -> int:
    P9182_RESEARCH_ROOT.mkdir(parents=True, exist_ok=True)
    (P919_RESEARCH_ROOT / "manifests").mkdir(parents=True, exist_ok=True)

    # Phase 9.18.2 reconciliation & Dataset V2
    rv_rec = build_rv_reconciliation()
    fig_mat = build_40_figure_matrix()
    dv2 = build_intervention_dataset_v2()
    (P9182_RESEARCH_ROOT / "rv_reconciliation.json").write_text(json.dumps(rv_rec, indent=2), encoding="utf-8")
    (P9182_RESEARCH_ROOT / "figure_matrix_40.json").write_text(json.dumps(fig_mat, indent=2), encoding="utf-8")

    # Phase 9.19 lab inventory & LAB01-LAB80
    svc = ValidationLabService()
    svc.db.sync_inventory(svc.get_providers(), svc.get_guests(), svc.get_snapshots())
    res = run_lab01_to_lab80(dataset_v2_summary=dv2)
    res["dataset_v2"] = dv2
    res["rv_reconciliation_summary"] = rv_rec.get("original_counts", {})
    res["figure_matrix_generated"] = sum(1 for f in fig_mat if f["status"] == "GENERATED")
    res["figure_matrix_not_generated"] = sum(1 for f in fig_mat if f["status"] == "NOT_GENERATED")
    svc.db.save_experiments(res["scenarios"])
    svc.db.log_audit("LAB_PIPELINE_RUN", "pipeline", f"LAB01-LAB80 counts={res['metrics']['counts']}")

    out = P919_RESEARCH_ROOT / "manifests" / "phase9_19_results.json"
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")

    print(json.dumps({
        "manifest": str(out),
        "db_integrity": svc.db.integrity_check(),
        "db_counts": svc.db.counts(),
        "dataset_v2": dv2,
        "figure_matrix": {"generated": res["figure_matrix_generated"], "not_generated": res["figure_matrix_not_generated"]},
        "lab_metrics": res["metrics"],
        "benchmarks": res["benchmarks"],
    }, indent=2))
    return 0 if res["metrics"]["counts"].get("FAIL", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
