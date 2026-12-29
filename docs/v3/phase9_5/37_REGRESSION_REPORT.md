# Regression Report

> TRINETRA v3.0 — Phase 9.5 | Final Measured Results | `SAFE_MODE=True` | `COLLECTION_DISABLED` default

- **Targeted Phase 9.4 + 9.5 tests:** `13 passed in 127.58s` (exit `0`, 0 failures, 0 skips)
- **Full isolated regression suite (`pytest -q`):** **`689 passed, 42 warnings in 340.12s`** (exit `0`, 0 failures, 0 skips; up from `681` baseline -> `+8` new Phase 9.5 tests)
- **Frontend production build (`npm run build`):** **`1,771` modules transformed in `10.81s`** (exit `0`, up from `1,752` baseline -> `+19` modules: `UniversalDataViewer.jsx` + 18 `Neti*` pages)
- **Launcher preflight (`START_TRINETRA.bat -CheckOnly`):** exit **`0`**, all prerequisites `[OK]`, `DB_OK version=2 incidents=257 tables=12 chain_valid=True`
- **OpenAPI inventory:** **`413` paths / `423` operations** (`+26` new Phase 9.5 operations under `/api/v3/network-intelligence`)
- **React `.jsx` page inventory:** **`169` pages** (`151 + 18`)
- **Playwright verification (`scripts/verify_phase9_5_browser.py`):** **`18/18` pages `ok=True`, `fetch_err=False`, `c_err=0`, `p_err=0`**; responsive screenshots verified at `1920x1080` and `1024x768` after fixing `NetiCommandCentrePage.jsx` badge grid (`xl:grid-cols-5` + `flex-wrap`). Note: script hung on Windows `browser.close()` after writing all screenshots (`resp_1024_command.png` verified visually) and was terminated cleanly.
- **Protected artifacts (`docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`):** **`9/9 MATCHED`, `0 mismatches`**, including operational `artifacts/incidents/cyberheal.db` (`8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72`).
