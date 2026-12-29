# Regression Report

> TRINETRA v3.0 — Phase 9.6 | Final Measured Verification | `SAFE_MODE=True` | `COLLECTION_DISABLED` default

- **Focused tests (`test_phase9_6_identity_intelligence.py` + `9.5.1` + `9.5` + `9.4`):** **`26 passed in 13.43s`** (exit `0`)
- **Full isolated regression suite (`pytest -q`):** **`702 passed, 42 warnings in 149.20s`** (exit `0`, `0` failures, `0` skips; `+6` over `696` baseline)
- **Production frontend build (`npm run build`):** **`1,797` modules transformed in `5.38s`** (exit `0`)
- **Launcher preflight (`START_TRINETRA.bat -CheckOnly`):** **exit `0`**, `DB_OK version=2 incidents=257 tables=12 chain_valid=True`
- **Playwright 24-page verification (`scripts/verify_phase9_6_browser.py`):** **`24/24` `ok=True`, `c_err=0`, `p_err=0`, `ports_released=True`, `total=36,198.47ms`, `shutdown=1,859.70ms`, `EXIT=0`**
- **OpenAPI Inventory:** **`443` paths / `454` operations** (`27` under `/api/v3/identity-intelligence`)
- **React `.jsx` Pages:** **`193`** (`169 + 24` exact)
- **Architecture SVG Diagrams:** **`97`** (`85 + 12` new: `86`–`97`)
- **Protected Artifacts (`docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`):** **`9/9 MATCHED`, `0 mismatches`**, incl. `artifacts/incidents/cyberheal.db` (`8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72`).
