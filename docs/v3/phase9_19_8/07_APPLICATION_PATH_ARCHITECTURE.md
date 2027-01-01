# Phase 9.19.8 — 07 Application Path Architecture

- **Centralized helpers added to `src/shield_rca/v3/core/portable_paths.py`:** `get_default_dataset_root()`, `get_default_export_root()`, `get_default_research_root()`.
- **Hardcoded `D:\TRINETRA` cleanup:** `configs/` reduced from **`29 → 0`**; `src/` reduced from **`84 → 66`** (remaining hits are optional `_DEV_` fallbacks guarded by mode checks + defensive write-blocklist strings in `validation_lab/config.py`).
- **Writable isolation verified in fresh frozen `9.19.8`:** **`12/12`** SQLite DBs created strictly under `data_root/databases/` (including `application_recovery.db`), **`0`** files in `_internal/artifacts/`.
