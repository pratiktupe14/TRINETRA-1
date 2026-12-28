# 12 — Bounded DuckDB & Polars Analytical Engine

Analytical queries in `service.py` and `quality.py` enforce:
- In-memory DuckDB connections only (`:memory:`).
- Explicit `SET memory_limit = '256MB'` and `SET threads TO 2` (clamped 1–4).
- Fixed parameterized queries (`SELECT COUNT(*) FROM read_parquet(?)`, `DESCRIBE SELECT * FROM read_parquet(?)`).
- **Zero arbitrary SQL execution endpoints.**
- Group-by column validated strictly against the target Parquet schema's actual column names before invoking Polars `group_by().len().sort().limit(20)`.

See diagram: [19_duckdb_polars_analytics.svg](../diagrams/19_duckdb_polars_analytics.svg).
