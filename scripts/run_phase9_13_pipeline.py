"""Run Phase 9.13 BR01-BR40 experiments, persist SQLite WAL DB, and save manifests."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"D:\TRINETRA\TRINETRA-main")
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.backup_disaster_recovery import (
    BACKUP_RESEARCH_ROOT,
    BdrRepository,
    DEFAULT_BDR_DB_PATH,
    DEFAULT_BDR_REPO_ROOT,
    RepositoryRegistry,
)
from shield_rca.v3.backup_disaster_recovery.experiments_br01_br40 import run_br01_to_br40


def main() -> None:
    res = run_br01_to_br40()
    db = BdrRepository(DEFAULT_BDR_DB_PATH)
    reg = RepositoryRegistry(DEFAULT_BDR_REPO_ROOT)
    for r in reg.list_all():
        db.upsert_repo(r)
    db.save_experiments(res["scenarios"])
    db.log_audit("BR01_BR40_RUN", "research_pipeline", f"Completed {res['metrics']['passed']}/{res['metrics']['total_scenarios']} BR experiments", res["metrics"])

    res["db_integrity"] = db.integrity_check()
    res["db_counts"] = db.counts()

    man_dir = BACKUP_RESEARCH_ROOT / "manifests"
    man_dir.mkdir(parents=True, exist_ok=True)
    out = man_dir / "phase9_13_results.json"
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res["metrics"], indent=2))
    print(f"DB={res['db_integrity']} COUNTS={res['db_counts']}")
    print(f"BENCHMARKS={json.dumps(res['benchmarks'])}")


if __name__ == "__main__":
    main()
