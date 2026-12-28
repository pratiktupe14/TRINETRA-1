# 22 — Regression & Launcher Verification Report

- **Targeted Phase 9.0E Tests:** `5 passed in 46.28s`.
- **Full Isolated `pytest -q`:** **`657 passed, 0 failed, 0 skipped`** (`184.83s` / `3:04`; `42` pre-existing scikit-learn singular-matrix warnings in `tests/test_real_data_benchmark.py`).
- **Operational DB Hash:** `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72` (`DB_UNCHANGED=True`).
- **Protected Artifacts:** Pre `9/9`, Post `9/9`.
- **OpenAPI Inventory:** **`309` paths / `315` HTTP method-path operations** (`+10` new ops -> `23` `/api/v3/data-engineering/*` ops).
- **Launcher Preflight (`START_TRINETRA.bat -CheckOnly`):** **PASSED** (`DB_OK version=2 incidents=257 tables=12 chain_valid=True`, ports `8000` & `5173` available).
