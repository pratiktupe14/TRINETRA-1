# TRINETRA v3.0 — Approved Database Architecture

Confirmed target architecture (local-first; no servers installed or migrations run in Phase 9.0B.1):
- **PostgreSQL (`SQLAlchemy` / `Alembic`):** Primary centralized operational database (`PLANNED`, Phase 9.0C).
- **SQLite WAL v2:** Existing application compatibility & offline endpoint storage (`AVAILABLE`, untouched).
- **DuckDB:** Analytical SQL queries & dataset research (`PLANNED`, Phase 9.0D).
- **Apache Parquet (`PyArrow` / `Polars`):** Processed datasets & ML features (`PLANNED`, Phase 9.0D).
- **Redis:** Optional future caching & queue infrastructure (`UNCONFIGURED`).
- **pgvector:** Future semantic knowledge retrieval (`PLANNED`).
- **S3-compatible object storage:** Future independent off-device backups & large artifacts (`UNCONFIGURED`).
