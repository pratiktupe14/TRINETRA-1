# Regression Results — Phase 9.19.3

- Focused desktop tests (`test_phase9_19_3_desktop.py`): **`6 passed in 45.24s, 0 warnings`** (`DESK_TEST_RC=0`).
- Desktop smoke test (`desktop_app.py --smoke-test`): **`SMOKE_OK` (`245.2 ms`, `SMOKE_RC=0`)**.
- Frontend build (`npm run build`): **PASS** (`51.70s`, `1945` modules, `44.70 kB` gzip JS).
- Launcher preflight (`START_TRINETRA.bat -CheckOnly`): **PASS** (`CHECKONLY_RC=0`, `DB_OK version=2 incidents=257 tables=12 chain_valid=True`).
- **Full single-pass `pytest -q` (`task-23135`):** **`819 passed in 676.14s (0:11:16)` — `0 failed, 0 skipped, 0 warnings` (`PYTEST_EXIT=0`).**
