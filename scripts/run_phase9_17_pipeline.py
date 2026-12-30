"""Run Phase 9.17 DT01-DT60 experiments, scalability benchmarks & persist SQLite WAL DB."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"D:\TRINETRA\TRINETRA-main")
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.digital_twin import DEFAULT_UDT_DB_PATH, UDT_RESEARCH_ROOT, UdtRepository
from shield_rca.v3.digital_twin.adapters_and_graph import build_unified_twin_seed
from shield_rca.v3.digital_twin.experiments_dt01_dt60 import run_dt01_to_dt60


def main() -> None:
    res = run_dt01_to_dt60()
    db = UdtRepository(DEFAULT_UDT_DB_PATH)
    ents, rels = build_unified_twin_seed()
    db.upsert_seed([e.model_dump() for e in ents], [r.model_dump() for r in rels])
    db.save_experiments(res["scenarios"])
    db.log_audit("DT01_DT60_RUN", "research_pipeline", f"Completed {res['metrics']['passed']}/{res['metrics']['total_scenarios']} DT scenarios")

    res["db_integrity"] = db.integrity_check()
    res["db_counts"] = db.counts()

    out = UDT_RESEARCH_ROOT / "manifests" / "phase9_17_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res["metrics"], indent=2))
    print(f"DB={res['db_integrity']} COUNTS={res['db_counts']}")
    print(f"BENCHMARKS={json.dumps(res['benchmarks'])}")


if __name__ == "__main__":
    main()
