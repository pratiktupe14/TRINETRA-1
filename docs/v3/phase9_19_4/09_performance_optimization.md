# Phase 9.19.4 — 09 Performance Optimization

## Root Cause Profiling (Source Mode `api.main` Import Trace)
Tracing exact first-importers inside `api.main`:
- **`api.routes`: `12,096.1 ms` (71.2% of router import time)** — pulls `pandas` (`telemetry/dataset_builder.py:17`), `sklearn` (`telemetry/preprocessor.py:20`), and `torch` (`world_model/loss.py:11`) transitively through package `__init__.py` eager imports.
- **`api.v3_network_intelligence_routes`: `1,111.8 ms`**
- **`api.v3_data_engineering_routes`: `737.9 ms`** — eagerly imported `polars` and `duckdb`.
- **`api.v3_storage_routes`: `667.3 ms`**
- **`api.shadow_routes`: `407.6 ms`**

## Implemented Optimizations (Zero Security Weakening)
1. **Deferred `duckdb` import** in `src/shield_rca/v3/data_engineering/service.py` (moved into `query_parquet_summary_duckdb`).
2. **Deferred `polars` import** in `src/shield_rca/v3/data_engineering/quality.py` and `configs/api/v3_data_engineering_routes.py`.
3. **Removed import-time filesystem write** (`ARTIFACTS_DIR.mkdir(...)`) in `src/shield_rca/incident_approval_store.py`.
4. **Removed external Google Fonts fetch** from `index.html` (eliminates network-timeout stalls in offline launches).
5. **Added `--profile-startup` instrumentation** in `src/shield_rca/v3/desktop/desktop_app.py` (`TRINETRA_STARTUP_PROFILE_PATH`).

## Remaining Opportunity (Deferred to Future Phase)
Convert `src/shield_rca/telemetry/__init__.py`, `network_state/__init__.py`, and `world_model/__init__.py` to PEP 562 lazy `__getattr__` and lazily instantiate `predictive_service` inside `api/predict_routes.py` so `torch`/`sklearn`/`pandas` are NOT loaded at backend boot (`heavy_modules_loaded_at_boot` currently still reports `True` for all 7 modules).
