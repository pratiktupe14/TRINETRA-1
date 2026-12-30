# Regression Report (Phase 9.15.1 + Phase 9.16)

- **Single-pass full isolated `pytest -q`:** **`791 passed, 0 failed, 0 skipped, 42 warnings in 227.83s (0:03:47)`**
  - Previous baseline: `787` + `2` Phase 9.15.1 + `2` Phase 9.16 = **`791`**
- **Protected artifacts (before & after):** `9 matched, 0 failed`
- **Frontend build (`npm run build`):** `1922 modules transformed · built in 6.15s · 318 React pages`
- **Launcher (`START_TRINETRA.bat -CheckOnly`):** `[OK] All startup prerequisites satisfied`
- **Playwright E2E:** `7/7 igv_* pages, api_failures=0, ports_released=True, persisted_identities_after_restart=3, persisted_campaigns_after_restart=1, persisted_policy_evals_after_restart=1`
