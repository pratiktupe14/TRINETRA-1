# DuckDB Analytical Engine Report

- Installed: `duckdb 2.0.1`.
- Enforces `memory_limit=256MB`, `threads=2`, temp dir, parameterized queries, and zero arbitrary SQL.
- Live benchmark (`44` registry entries, `10` categories): ingest `588.87 ms`, aggregate p50 **`80.51 ms`**, p95 **`122.55 ms`**.
- Parquet bulk datasets reserved for Phase 9.0D.
