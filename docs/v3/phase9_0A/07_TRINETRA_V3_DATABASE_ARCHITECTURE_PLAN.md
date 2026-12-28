# TRINETRA v3.0 — Proposed Database & Storage Architecture

- **SQLite WAL v2 (EXISTING — Keep):** Backward-compatible local operational store (`13` physical tables, hash-chained `audit_events`).
- **PostgreSQL (PLANNED — Optional Future):** Centralized multi-endpoint inventory, incidents, RBAC, approvals, agent runs, and recovery outcomes.
- **DuckDB (PLANNED):** Embedded SQL analytics over Parquet for large offline datasets (`LANL`, `AIOps 2020`, `LogHub`) without server overhead.
- **Apache Parquet (PLANNED):** Columnar processed datasets, temporal features, train/val/test splits, and future `08_`/`09_` causal records.
- **Optional Deferred Infrastructure:** Redis (bounded queues/cache), immutable object storage (authorized backups), vector retrieval (only if justified).
- **Cross-Cutting Controls:** Schema versioning, retention limits, PII minimization, RBAC, encryption-at-rest for future production, backward-compatible SQLite fallback, SHA-256 audit hash chaining, and full provenance manifests.
