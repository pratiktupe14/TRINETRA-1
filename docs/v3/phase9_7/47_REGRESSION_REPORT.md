# Regression Report

> TRINETRA v3.0 — Phase 9.7 | Final Measured Verification | `SAFE_MODE=True` | `SHADOW_RESEARCH_DISABLED` default

- **Focused tests (`test_phase9_7_anomaly_intelligence.py` + `test_phase9_6_identity_intelligence.py`):** **`11 passed in 25.92s`** (exit `0`)
- **Full isolated regression suite (`pytest -q`):** **`707 passed, 42 warnings in 160.27s`** (exit `0`, `0` failures, `0` skips; `+5` over `702` baseline)
- **Production frontend build (`npm run build`):** **`1,827` modules transformed in `12.31s`** (exit `0`)
- **Launcher preflight (`START_TRINETRA.bat -CheckOnly`):** **exit `0`**, `DB_OK version=2 incidents=257 tables=12 chain_valid=True`
- **Playwright 30-page verification (`scripts/verify_phase9_7_browser.py`):** **`30/30` `ok=True`, `c_err=0`, `p_err=0`, `ports_released=True`, `total=39,399.91ms`, `shutdown=1,797.50ms`, `EXIT=0`**
- **OpenAPI Inventory:** **`456` paths / `467` operations** (`13` under `/api/v3/anomaly-intelligence`)
- **React `.jsx` Pages:** **`223`** (`193 + 30` exact)
- **Architecture SVG Diagrams:** **`112`** (`97 + 15` new: `98`–`112`)
- **Protected Artifacts (`docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`):** **`9/9 MATCHED`, `0 mismatches`**, incl. `artifacts/incidents/cyberheal.db` (`8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72`).
