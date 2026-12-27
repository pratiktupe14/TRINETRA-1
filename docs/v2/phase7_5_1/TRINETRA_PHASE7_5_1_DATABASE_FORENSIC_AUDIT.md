# TRINETRA v2.0 — Phase 7.5.1 Protected Database Forensic Audit

## Executive Finding

- **Historical Expected (`docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`):** `3,551,232` bytes · SHA-256 `ee647d7e68ed373d4cf88b5b9531346401282c95e66fe6b71ddec7bd9753d288`
- **Current Operational (`artifacts/incidents/cyberheal.db`):** `3,555,328` bytes (`+4,096` bytes / `+1` SQLite page) · SHA-256 `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72`
- **LastWriteTimeUtc:** `2026-12-27T13:33:13Z` (exact window of Phase 7.4 Playwright run `task-18371`, `13:32:41Z`–`13:35:00Z`)
- **Trusted Exact Backup Found:** `D:\TRINETRA\tmp\pytest_iso_681_unit\cyberheal.db` (`3,551,232` bytes, exact SHA-256 `ee647d7e68ed373d4cf88b5b9531346401282c95e66fe6b71ddec7bd9753d288`)

## Read-Only Integrity Checks

| Check | Result |
|---|---|
| `PRAGMA journal_mode` | `wal` |
| `PRAGMA page_size` / `page_count` | `4096` / `868` |
| `PRAGMA integrity_check` | `ok` |
| `PRAGMA foreign_key_check` | `[]` (`0` violations) |
| Schema Migrations | `1: initial_cyberheal_11_table_schema`, `2: cyberheal_performance_indexes` |
| Tables Identical | `True` (`13` tables including `sqlite_sequence`) |
| Unchanged Tables (row-for-row) | **`12 / 13`** (`incidents: 257`, `audit_events: 801`, `agent_executions: 1722`, `guardian_decisions: 174`, `incident_evidence: 552`, `reflective_learning_records: 267`, `replay_sessions: 6`, `response_executions: 42`, `response_proposals: 128`, `schema_migrations: 2`, `sqlite_sequence: 1`, `verification_records: 39`) |

## Exact Logical Difference (`human_approvals`, `234` → `234`)

Exactly **`4` rows** transitioned `decision` and `authorization_status` from **`PENDING` → `EXPIRED`** when `App.jsx` polled `GET /api/v1/approvals/pending` during Phase 7.4 Playwright without `TRINETRA_DB_PATH` isolated:

| Approval ID | Incident ID | `decision` | `authorization_status` |
|---|---|---|---|
| `APPR-5273F114` | `INC-D1961EAE` | `PENDING` → `EXPIRED` | `PENDING` → `EXPIRED` |
| `APPR-8DBFE51D` | `INC-164DABB6` | `PENDING` → `EXPIRED` | `PENDING` → `EXPIRED` |
| `APPR-B7150A02` | `INC-CORR-0BB2110D` | `PENDING` → `EXPIRED` | `PENDING` → `EXPIRED` |
| `APPR-E52CA428` | `INC-TEST-57def7` | `PENDING` → `EXPIRED` | `PENDING` → `EXPIRED` |

Zero rows were inserted or deleted. All **`8/8`** protected ML model/scaler checkpoints remain bit-identical.
