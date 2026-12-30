"""Run Phase 9.16 IG01-IG60 experiments, persist isolated SQLite WAL DB & manifest."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"D:\TRINETRA\TRINETRA-main")
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.identity_governance import DEFAULT_IGV_DB_PATH, IGV_RESEARCH_ROOT, IgvRepository
from shield_rca.v3.identity_governance.experiments_ig01_ig60 import run_ig01_to_ig60


def main() -> None:
    res = run_ig01_to_ig60()
    db = IgvRepository(DEFAULT_IGV_DB_PATH)
    db.upsert_providers(res["providers"])
    db.save_experiments(res["scenarios"])
    db.log_audit("IG01_IG60_RUN", "research_pipeline", f"Completed {res['metrics']['passed']}/{res['metrics']['total_scenarios']} IG scenarios")

    res["db_integrity"] = db.integrity_check()
    res["db_counts"] = db.counts()

    out = IGV_RESEARCH_ROOT / "manifests" / "phase9_16_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res["metrics"], indent=2))
    print(f"DB={res['db_integrity']} COUNTS={res['db_counts']}")


if __name__ == "__main__":
    main()
