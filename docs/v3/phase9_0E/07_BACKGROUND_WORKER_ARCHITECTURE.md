# 07 — Background Processing Worker Architecture

Implemented in `job_lifecycle.py`, `job_repository.py`, and `worker.py`:
- **Execution Model:** Single-worker (`max_workers=1`) governed cooperative executor backed by isolated SQLite (`processing_metadata/de_jobs_v2.sqlite`; strictly refuses `cyberheal.db`).
- **Atomic Claim:** `BEGIN IMMEDIATE` SQLite transaction with CAS status check (`WHERE status = 'QUEUED'`) prevents duplicate ownership across processes/reloads.
- **Leases & Heartbeats:** Explicit `worker_id`, `lease_expires_at`, and `heartbeat_at`.
- **Idempotency:** Unique `idempotency_key` returns existing job on duplicate submission.
- **Independent Verification:** `VALIDATING` stage opens committed Parquet via `pyarrow.parquet.ParquetFile`, verifies row/col counts & SHA-256, records `de_lineage`, and rejects completion if blocking validation errors occur or output artifacts are missing.

See diagram: [21_background_worker_lifecycle.svg](../diagrams/21_background_worker_lifecycle.svg).
