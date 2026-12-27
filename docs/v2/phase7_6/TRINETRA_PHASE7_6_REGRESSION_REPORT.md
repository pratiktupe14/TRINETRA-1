# TRINETRA v2.0 — Phase 7.6 Regression Report

- **Command:** Full isolated `pytest -q` (`613` baseline + `6` Phase 7.6 tests = **`619` collected**) under `D:\TRINETRA\tmp\p76_pytest_iso`.
- **Result:** **`619 passed, 0 failed, 0 skipped`** (`272.71s`, `42` sklearn `Ridge` singular matrix warnings).
- **Operational DB Before / After:** `8ad92e2b...` / `8ad92e2b...` (**`DB_UNCHANGED_BY_PYTEST=True`**).
- **Protected Artifacts:** **`9/9`** match approved manifest (`8/8` ML checkpoints bit-identical to v1.0.0; `cyberheal.db` matches operator-approved baseline).
- **Launcher Check:** `START_TRINETRA.bat -CheckOnly` exited `0` (`incidents=257 tables=12 chain_valid=True`, ports `8000`/`5173` available).
