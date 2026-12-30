# Regression Report (Phase 9.13.1 + Phase 9.14)

- **Single-pass full isolated `pytest -q`:** **`782 passed, 0 failed, 0 skipped, 42 warnings in 356.11s (0:05:56)`**
  - Previous accounted baseline: `777` + `2` Phase 9.13.1 + `3` Phase 9.14 = **`782`**
  - The 7 previously transient `BLOCKED_RESOURCE` hits inside `tests/test_phase9_7_1_training_engine.py` are now deterministic unit tests while preserving `test_production_ram_gate_blocks_low_memory` and all production RAM thresholds untouched.
- **Protected artifacts (before & after):** `9 matched, 0 failed`
- **Frontend build (`npm run build`):** `1908 modules transformed · built in 21.57s · 304 React pages`
- **Launcher (`START_TRINETRA.bat -CheckOnly`):** `[OK] All startup prerequisites satisfied`
- **Playwright E2E:** `7/7 sci_* pages, api_failures=0, ports_released=True, persisted_projects_after_restart=1, persisted_plans_after_restart=1`
