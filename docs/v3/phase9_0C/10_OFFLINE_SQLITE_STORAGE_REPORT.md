# Offline V3 SQLite Storage Report

`OfflineSqliteStore` enforces WAL mode, schema versioning, idempotent `idempotency_key` deduplication, `PENDING_SYNC` status metadata, and rejects protected operational artifacts via `is_protected_artifact_path()`.
