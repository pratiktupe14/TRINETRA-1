# 02 — Data Engineering Architecture

Phase 9.0D extends TRINETRA v3.0 with a disk-backed, bounded-memory analytical data plane separate from operational databases and legacy ML model artifacts.

## Layer Separation
1. **Read-Only Raw Source Layer:** Organized `<DATASET_ROOT>/01_*` through `11_*` (never mutated).
2. **Security Validation Layer (`security.py`):** Blocks path traversal, absolute/drive paths, symlinks/junctions, executable extensions, incomplete downloads (`.crdownload`, `.part`, `.tmp`), HTML-disguised files, and writes to protected artifacts.
3. **Adapter & Schema Layer (`adapters.py`, `schemas.py`):** 30 domain adapters across 6 security domains; 7 schemas separating legacy Domain A (280-D) & Domain B (65-D) from 5 v3 Parquet schemas.
4. **Streaming & Storage Layer (`ingestion.py`, `jobs.py`):** Generator-based CSV/CSV.GZ/log readers, atomic `.parquet.tmp` → `.parquet` ZSTD commits, SQLite job checkpoints (`de_jobs.sqlite`, separate from `cyberheal.db`).
5. **Analytics & Quality Layer (`quality.py`, `service.py`, `splitting.py`):** Polars lazy null/duplicate audits, bounded DuckDB summaries (`256 MB`, `2 threads`), chronological & entity-grouped splits, train-only Z-score scaling.
6. **API & UI Layer:** `/api/v3/data-engineering/*` FastAPI router and 8 React pages under `src/pages/data_engineering/`.

See diagram: [15_data_engineering_pipeline.svg](../diagrams/15_data_engineering_pipeline.svg).
