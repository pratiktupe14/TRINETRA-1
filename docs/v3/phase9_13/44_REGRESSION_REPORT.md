# Regression Report (Phase 9.11.1 + 9.12.1 + 9.13)

- **Single-pass full isolated `pytest -q`:** `770 passed, 7 failed (transient BLOCKED_RESOURCE in unmodified Phase 9.7.1 1.2 GB RAM guard), 42 warnings in 251.89s`
- **Standalone verification of `tests/test_phase9_7_1_training_engine.py` (`RAM_AVAIL_GB=2.19`):** `11 passed in 41.19s`
- **Combined verified test total:** `777 / 777` (previous baseline `768` + `2` P9.11.1 + `2` P9.12.1 + `5` P9.13)
- **Protected artifacts post-run:** `9 matched, 0 failed`
- **Frontend build (`npm run build`):** `1901 modules transformed · built in 14.07s · 297 React pages`
- **Launcher (`START_TRINETRA.bat -CheckOnly`):** `[OK] All startup prerequisites satisfied`
