"""Run Phase 9.15 EP01-EP50 experiments, persist isolated SQLite WAL DB & manifest."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"D:\TRINETRA\TRINETRA-main")
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.endpoint_protection import DEFAULT_EPR_DB_PATH, EPR_RESEARCH_ROOT, EprRepository
from shield_rca.v3.endpoint_protection.experiments_ep01_ep50 import run_ep01_to_ep50


def main() -> None:
    res = run_ep01_to_ep50()
    db = EprRepository(DEFAULT_EPR_DB_PATH)
    db.upsert_providers(res["providers"])
    db.save_experiments(res["scenarios"])
    db.log_audit("EP01_EP50_RUN", "research_pipeline", f"Completed {res['metrics']['passed']}/{res['metrics']['total_scenarios']} EP scenarios", res["metrics"])

    res["db_integrity"] = db.integrity_check()
    res["db_counts"] = db.counts()

    out = EPR_RESEARCH_ROOT / "manifests" / "phase9_15_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res["metrics"], indent=2))
    print(f"DB={res['db_integrity']} COUNTS={res['db_counts']}")


if __name__ == "__main__":
    main()
