# Regression Report

> TRINETRA v3.0 — Phase 9.5.1 | Final Measured Verification | `SAFE_MODE=True` | `COLLECTION_DISABLED` default

- **Focused tests (`test_phase9_5_1_hardening.py` + `test_phase9_5_network_intelligence.py` + `test_phase9_4_endpoint_intelligence.py`):** **`20 passed in 15.65s`** (exit `0`)
- **Full isolated regression suite (`pytest -q`):** **`696 passed, 42 warnings in 165.41s`** (exit `0`, `0` failures, `0` skips; `+7` over `689` baseline)
- **Production frontend build (`npm run build`):** **`1,772` modules transformed in `5.42s`** (exit `0`)
- **Launcher preflight (`START_TRINETRA.bat -CheckOnly`):** **exit `0`**, `DB_OK version=2 incidents=257 tables=12 chain_valid=True`
- **3 Consecutive Playwright Clean-Exit Runs (`scripts/verify_phase9_5_browser.py`):**
  - Run 1: `18/18` `ok=True`, `export_dialog=True`, `ports_released=True`, `total=44,174.89ms`, `shutdown=1,912.23ms`, **`EXIT=0`**
  - Run 2: `18/18` `ok=True`, `export_dialog=True`, `ports_released=True`, `total=38,381.10ms`, `shutdown=1,860.00ms`, **`EXIT=0`**
  - Run 3: `18/18` `ok=True`, `export_dialog=True`, `ports_released=True`, `total=37,752.10ms`, `shutdown=1,729.25ms`, **`EXIT=0`**
- **Final modal portal re-verification Run:** `18/18` `ok=True`, `export_dialog=True`, `ports_released=True`, `total=38,162.93ms`, `shutdown=1,798.16ms`, **`EXIT=0`**; dead-centered modal visually inspected.
- **OpenAPI Inventory:** **`417` paths / `427` operations** (`30` under `/api/v3/network-intelligence`)
- **React `.jsx` Pages:** **`169`** (exact)
- **Architecture SVG Diagrams:** **`85`** (`79 + 6` new: `80`–`85`)
- **Protected Artifacts (`docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`):** **`9/9 MATCHED`, `0 mismatches`**, incl. `artifacts/incidents/cyberheal.db` (`8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72`).
