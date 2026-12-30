# Regression Report (Phase 9.14.1 + Phase 9.15)

- **Single-pass full isolated `pytest -q`:** **`787 passed, 0 failed, 0 skipped, 42 warnings in 278.82s (0:04:38)`**
  - Previous baseline: `782` + `3` Phase 9.14.1 + `2` Phase 9.15 = **`787`**
- **Protected artifacts (before & after):** `9 matched, 0 failed`
- **Frontend build (`npm run build`):** `1915 modules transformed · built in 14.14s · 311 React pages`
- **Launcher (`START_TRINETRA.bat -CheckOnly`):** `[OK] All startup prerequisites satisfied`
- **Playwright E2E:** `7/7 epr_* pages, api_failures=0, ports_released=True, persisted_proposals_after_restart=1, persisted_quarantine_after_restart=1, persisted_reviews_after_restart=1`
