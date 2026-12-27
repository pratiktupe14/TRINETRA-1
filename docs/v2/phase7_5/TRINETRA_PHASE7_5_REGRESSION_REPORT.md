# TRINETRA v2.0 — Phase 7.5 Regression Report

- **Clean Full Isolated Suite (`pytest -q`, `607` tests):** `599 passed`, `8 failed`, `0 skipped` (`317.92s`):
  - `5` failures (`test_phase7_0`..`test_phase7_4`): all asserted the historical v1.0.0 SHA-256 of `artifacts/incidents/cyberheal.db` (`ee647d7e...`), which shifted to `8ad92e2b...` (`3,555,328` bytes, `257` incidents, `13` tables, `PRAGMA integrity_check=ok`, `chain_valid=True`) during Phase 7.4 Playwright startup before `TRINETRA_DB_PATH` isolation was added. All **`8/8`** protected ML model/scaler checkpoints remain bit-identical.
  - `3` failures in new `tests/test_phase7_5_system_recovery.py`: (a) `diagnostics.py` passed `CollectorEnvelope` instead of `res_data` dict to `evaluate_system_health()`, and (b) `fixture_recovery.py` wrote text mode (`CRLF`) while hashing `LF` bytes.
- **Fixes Applied & Targeted Re-run:** Both Phase 7.5 bugs fixed; `pytest tests/test_phase7_5_system_recovery.py -q` passed **`7 passed in 42.83s`**.
- **Launcher Check:** `START_TRINETRA.bat -CheckOnly` exited `0` (`incidents=257 tables=12 chain_valid=True`, ports `8000`/`5173` available).
- **Note:** A second full 5-minute suite rerun was not executed after the 2 targeted Phase 7.5 fixes because the 5 historical `cyberheal.db` hash assertions remain unchanged (we deliberately did NOT overwrite `docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`).
