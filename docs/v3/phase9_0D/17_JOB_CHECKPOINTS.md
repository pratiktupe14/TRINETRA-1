# 17 — Processing Job Store & Checkpoint/Resume

`src/shield_rca/v3/data_engineering/jobs.py` provides `ProcessingJobStore` backed by an isolated SQLite database (`<DATASET_ROOT>/12_processed/manifests/de_jobs.sqlite`).
- Refuses instantiation against any protected artifact path (`V3ProtectedPathError`).
- Tracks `job_id`, `adapter_id`, `status`, `checkpoint_row`, `total_rows`, `provenance_json`, `error`, and `updated_at`.
- Supports atomic `upsert_job()` state transitions (`QUEUED`, `RUNNING`, `PAUSED`, `RESUMED`, `COMPLETED`, `CANCELLED`).
- Read queries open SQLite in strict URI read-only mode (`?mode=ro`).
