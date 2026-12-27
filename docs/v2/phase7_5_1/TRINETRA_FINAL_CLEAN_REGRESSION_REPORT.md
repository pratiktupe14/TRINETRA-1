# TRINETRA v2.0 — Final Clean Regression Report (Phase 7.5.1 — RECONCILED)

- **Command:** Full isolated `pytest -q` with all temp DBs/stores under `D:\TRINETRA\tmp\p751_final_pytest_iso` (`SAFE_MODE=true`, `TRINETRA_CTU13_DIR` set).
- **Total Collected:** **`613`**
- **Passed:** **`613`**
- **Failed:** **`0`**
- **Skipped:** **`0`**
- **Warnings:** **`42`** (sklearn `Ridge` singular matrix warnings in `tests/test_real_data_benchmark.py`)
- **Duration:** `232.77s` (`3m 52s`)
- **Operational DB Before:** `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72`
- **Operational DB After:** `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72` (**`DB_UNCHANGED_BY_PYTEST=True`**)
- **Protected Artifacts:** **`9/9`** match updated manifest (`8/8` ML checkpoints bit-identical to v1.0.0; `cyberheal.db` matches operator-approved baseline).
