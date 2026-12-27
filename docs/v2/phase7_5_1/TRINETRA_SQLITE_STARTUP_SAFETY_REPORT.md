# TRINETRA v2.0 — SQLite Startup & Migration Safety Report (Phase 7.5.1)

- **Operational DB (`cyberheal.db`):** WAL journal mode, `schema_migrations` at version `2`, `PRAGMA integrity_check=ok`, `PRAGMA foreign_key_check=[]`.
- **Side Effect Identified:** `GET /api/v1/approvals/pending` auto-transitions past-expiration `PENDING` approvals to `EXPIRED` in place when called against the operational DB (confirmed during Phase 7.4 Playwright audit).
- **Mitigation:** All Phase 7.5 and Phase 7.5.1 test and Playwright harnesses strictly isolate `TRINETRA_DB_PATH` and subsystem DBs under `D:\TRINETRA\tmp\`.
- **Read-Only Launcher Preflight:** `START_TRINETRA.bat -CheckOnly` inspects integrity without mutating records.
