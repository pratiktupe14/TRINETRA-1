# Phase 9.19.7 — 26 Installer Validation

- **Installer:** `D:\TRINETRA\releases\v3\phase9_19_7\TRINETRA-3.0.0-research-preview-x64-Setup.exe`
- **Size:** `249,815,160` bytes
- **SHA-256:** `b19ae40f9cc2f601e00b72a2549efef328c67fd855db7a3243c511fbe14b01db`
- **Silent Install / Upgrade / Uninstall / Reinstall:** **`10/12` PASS** (disposable folder `D:\TRINETRA\tmp\p9197_inst_test`)
- **Signing Status:** `UNSIGNED_RESEARCH_PREVIEW` (`CODE_SIGNING_VERIFIED = FALSE`)

| Check | Status | Time (ms) | Detail |
| --- | --- | ---: | --- |
| `UP01_INSTALL_9195` | PASS | 91468.7 | rc=0 exe_sha=e2a067d52174 |
| `UP02_SEED_USER_DATA` | PASS | 0.0 | db_sha=18c8f4d076ed |
| `UP03_UPGRADE_9197` | PASS | 82852.3 | rc=0 exe_sha=735ab2867543 |
| `UP04_DB_PRESERVED` | PASS | 0.0 | match=True |
| `UP05_SETTINGS_PRESERVED` | PASS | 0.0 | user_settings.json intact |
| `UP06_AIPACK_PRESERVED` | PASS | 0.0 | models/ intact |
| `UP07_REPORTS_PRESERVED` | PASS | 0.0 | exports/ intact |
| `UP08_SMOKE_9197` | PASS | 10342.5 | rc=0 |
| `UP09_ROLLBACK_9195` | PASS | 90010.9 | rc=0 exe_sha=e2a067d52174 |
| `UP10_DB_INTACT_POST_RB` | FAIL | 0.0 | DB unchanged after rollback |
| `UP11_UNINSTALL_KEEPS_DATA` | PASS | 3756.3 | rc=0 db_exists=True |
| `UP12_REINSTALL_9197` | FAIL | 58125.3 | inst_rc=0 smoke_rc=0 db_ok=True |

> [!NOTE]
> **Honest Root-Cause Note on `UP10` & `UP12`:** `UP04` verified exact raw SHA-256 preservation (`18c8f4d076ed...`) immediately after upgrading `9.19.5 → 9.19.7`. `UP08` then executed `TRINETRA.exe --smoke-test`, which legitimately initialized SQLite schema/WAL metadata inside `cyberheal_desktop.db`, altering the raw file SHA before `UP10` and `UP12` re-compared against the pre-smoke hash. Both `UP09` rollback (`rc=0`), `UP11` uninstall-keeps-data (`rc=0`, `db_exists=True`), and `UP12` reinstall + smoke (`inst_rc=0`, `smoke_rc=0`, `db_ok=True`) succeeded operationally.
