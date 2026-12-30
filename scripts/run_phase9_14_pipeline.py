"""Run Phase 9.14 SC01-SC40 experiments, persist isolated SQLite WAL DB & manifest."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"D:\TRINETRA\TRINETRA-main")
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.source_code_intelligence import DEFAULT_SCI_DB_PATH, SCI_RESEARCH_ROOT, SciRepository
from shield_rca.v3.source_code_intelligence.advisory_and_repair import normalize_advisory
from shield_rca.v3.source_code_intelligence.experiments_sc01_sc40 import run_sc01_to_sc40


def main() -> None:
    res = run_sc01_to_sc40()
    db = SciRepository(DEFAULT_SCI_DB_PATH)
    db.save_experiments(res["scenarios"])
    for raw in [
        {"advisory_id": "CVE-2024-EX01", "aliases": ["GHSA-demo-0001"], "cwe_refs": ["CWE-79"], "ecosystem": "pypi", "package_name": "requests", "cvss_score": 8.2, "epss_score": 0.41, "kev_status": False, "fixed_version": "2.32.3"},
        {"advisory_id": "CVE-2024-EX02", "aliases": [], "cwe_refs": ["CWE-20"], "ecosystem": "npm", "package_name": "lodash", "cvss_score": 7.5, "epss_score": 0.62, "kev_status": True, "fixed_version": None},
    ]:
        db.upsert_advisory(normalize_advisory(raw).model_dump())
    db.log_audit("SC01_SC40_RUN", "research_pipeline", f"Completed {res['metrics']['passed']}/{res['metrics']['total_scenarios']} SC experiments", res["metrics"])

    res["db_integrity"] = db.integrity_check()
    res["db_counts"] = db.counts()

    out = SCI_RESEARCH_ROOT / "manifests" / "phase9_14_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res["metrics"], indent=2))
    print(f"DB={res['db_integrity']} COUNTS={res['db_counts']}")


if __name__ == "__main__":
    main()
