# Regression & E2E Verification — Phase 9.18.1

- **Single-pass isolated `pytest -q`:** **`801 passed, 0 failed, 0 skipped, 0 warnings`** in `284.97s (0:04:44)`
  - Prior Phase 9.18 baseline: `799 passed, 2 warnings`
  - Delta: `+2` tests (`tests/test_phase9_18_1_validation.py`), `-2` warnings (resolved `jsonschema.__version__` via `importlib.metadata.version("jsonschema")`)
- **Protected Artifacts (Post-Run SHA-256):** **`9/9` MATCH** (`cyberheal.db`: `8ad92e2b9772...`)
- **OpenAPI:** `660` paths, `672` operations
- **Frontend Build:** `npm run build` passed (`1937 modules`, `13.32s`, `333` React pages, `340` SVGs)
- **Launcher Check:** `START_TRINETRA.bat -CheckOnly` passed cleanly
- **Playwright E2E (`verify_phase9_18_browser.py`):** `8/8` `mlg_*` pages verified across `1920x1080`, `1366x768`, `1024x768`, `390x844`; `api_failures=0`, `persisted_promotions_after_restart=1`, `persisted_rollbacks_after_restart=1`, `ports_released=true`, `duration_ms=57224.1`
- **GPU Gate (`--mode gpu_train`):** Honestly returned `BLOCKED_RESOURCE` (`exit 2`, `C: free 10.37 GB < 15 GB` gate & `RAM 3.07 GB < 4 GB`)
