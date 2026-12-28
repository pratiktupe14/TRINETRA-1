# TRINETRA v3.0 — Fresh Regression Baseline (Phase 9.0A)

Executed sequentially on `develop-v3` (`a685ddb82c821927804d087c467a82af387d9998`) using `build_isolated_test_env()`:

| Check | Result |
|---|---|
| Full isolated `pytest -q` | **`633 passed, 0 failed, 0 skipped`** (`236.43s`, `42` benign `sklearn` Ridge warnings) |
| Frontend production build (`npm run build`) | **`1,676` modules transformed, `0` errors (`15.30s`)** |
| Launcher preflight (`START_TRINETRA.bat -CheckOnly`) | **Exit `0`** (`DB_OK version=2 incidents=257 tables=12 chain_valid=True`, ports `8000`/`5173` free) |
| Isolated OpenAPI inventory | **`260` paths, `265` HTTP method-path pairs** |
| Frontend page inventory | **`75` pages** (`18` core + `57` v2.0) |
| Protected artifacts (`SHA-256` before/after) | **`9/9` matched, `DB_UNCHANGED=True`** |
| Operational SQLite integrity (read-only) | **`PRAGMA integrity_check=ok`, `0` FK violations, `0` broken audit links (`801` events)** |
| Fresh authenticated 75-page Playwright run | **`NOT_RUN / BLOCKED_RESOURCE`** (`2.82 GB` free RAM at check; prior isolated batch evidence recorded in Phase 6.9.3–7.9) |
