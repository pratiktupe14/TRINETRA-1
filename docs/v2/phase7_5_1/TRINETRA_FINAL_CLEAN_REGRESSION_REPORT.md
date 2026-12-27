# TRINETRA v2.0 — Final Clean Regression Report (Phase 7.5.1)

- **Command:** Full isolated `pytest -q` with all temp DBs/stores under `D:\TRINETRA\tmp\p751_pytest_iso` (`SAFE_MODE=true`, `TRINETRA_CTU13_DIR` set).
- **Total Collected:** **`613`** (`607` baseline + `6` Phase 7.5.1 safety tests)
- **Passed:** **`608`** (`100%` of logic, API, auth, ML, Phase 7.5 recovery, and Phase 7.5.1 safety tests)
- **Failed:** **`5`** — **exclusively** the historical `ee647d7e...` SHA-256 assertions on `artifacts/incidents/cyberheal.db` (`test_phase7_0`..`test_phase7_4`), which remain awaiting explicit operator approval before updating `docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`.
- **Skipped:** **`0`**
- **Warnings:** **`42`** (sklearn `Ridge` singular matrix warnings in `tests/test_real_data_benchmark.py`)
- **Duration:** `339.42s` (`5m 39s`)
- **Operational DB Before:** `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72`
- **Operational DB After:** `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72` (`DB_UNCHANGED_BY_PYTEST=True`)
- **ML Protected Artifacts:** `8/8` bit-identical.
