# 22 — Database & Indexing Report
Separate writable SQLite DB (`<DATASET_ROOT>/12_processed/vulnerability_intelligence/trinetra_vuln_v3.sqlite`) with indexes on `cve_id`, `source`, `published_at`, `modified_at`, `snapshot_id`, `alias_id`, `canonical_id`, `(ecosystem, name)`.
- Strictly refuses protected paths (`cyberheal.db`).
- All connections explicitly closed in `finally:` blocks (Windows-safe).
- Atomic snapshot swap preserves previous `ACTIVE` snapshot on refresh failure (Experiment Q).
- Optional PostgreSQL remains unconfigured/not installed locally.
