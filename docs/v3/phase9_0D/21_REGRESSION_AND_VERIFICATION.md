# 21 — Regression & Launcher Verification Report

- **Full isolated `pytest -q`:** **`652 passed, 0 failed, 0 skipped`** (`42` pre-existing scikit-learn singular-matrix warnings in `tests/test_real_data_benchmark.py`), duration **`240.19s` (`4:00`)**.
- **Phase 9.0D tests (`tests/test_phase9_0d_data_engineering.py`):** **7 / 7 passed**.
- **Operational DB hash invariance:**
  - Pre: `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72`
  - Post: `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72`
  - **`DB_UNCHANGED=True`**
- **Protected Artifacts Manifest (`docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`):** Pre **`9/9`**, Post **`9/9`**.
- **OpenAPI Inventory:** **`300` paths**, **`305` HTTP method-path pairs** (`+13` new `/api/v3/data-engineering/*` ops).
- **Launcher Preflight (`START_TRINETRA.bat -CheckOnly`):** **PASSED** (`DB_OK version=2 incidents=257 tables=12 chain_valid=True`, ports `8000` & `5173` available).
- **Production Vite Build (`npm run build`):** **PASSED** (`1,696` modules transformed in `29.84s`).
