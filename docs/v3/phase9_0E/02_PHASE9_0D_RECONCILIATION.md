# 02 — Phase 9.0D Correction & Reconciliation Report

| Issue | Phase 9.0D Root Cause | Phase 9.0E Resolution | Status |
|---|---|---|---|
| **A — D3FEND 4,917 duplicates** | Generic adapter projected only first 3 CSV columns (`query_def_tech_label`, `top_def_tech_label`, `def_tactic_label`), discarding 23 columns incl. ontology URIs & predicates | Dedicated `normalize_d3fend()` preserves all 26 mapping cols + 190 `d3fend.csv` defs into `d3fend_entities.parquet` (824 entities, 10 same-label distinct IDs preserved) & `d3fend_relationships.parquet` (43,720 assertions, 1,430 unique edges, 0 dangling) | **RESOLVED** |
| **B — Jobs endpoint queued without worker** | `/jobs/start` persisted checkpoint only | Added `job_lifecycle.py` (11 states), `job_repository.py` (atomic `BEGIN IMMEDIATE` claim, leases, heartbeats, checkpoints, lineage), `worker.py` (single-worker executor w/ pause/resume/cancel/recovery) + `/worker/*` APIs | **RESOLVED** |
| **C — Sample compression ratios** | EPSS (`73.21×`) & D3FEND (`1,911.08×`) divided full file size by 5k-row Parquet size | Implemented `benchmark_reconciliation.py` computing `source_bytes_consumed / output_parquet_bytes`; corrected EPSS = **`2.006×`**, D3FEND = **`23.159×`** | **RESOLVED** |
| **D — Sample-only corpora** | Free RAM (`1.49 GB`) & `C:` (`2.46 GB`) prevented full multi-GB archive processing | Implemented bounded streaming, checkpoints, recovery, and `ResourceGovernor`; full multi-GB raw archive conversions remain intentionally deferred under guards | **MITIGATED** |
| **E — PostgreSQL unavailable** | Local server not installed | Preserved optional PostgreSQL/SQLAlchemy/Alembic code; operational offline job/checkpoint/lineage metadata runs on isolated SQLite (`de_jobs_v2.sqlite`) | **PRESERVED** |

Historical Phase 9.0D reports remain untouched.
