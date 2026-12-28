# 03 — Parquet Stack & Dependency Justification

| Package | Version | Role | Justification |
|---|---|---|---|
| `pyarrow` | 27.0.0 | Columnar Parquet writer | Native ZSTD compression, explicit row-group sizing, atomic file commits |
| `polars` | 2.2.0 | Lazy DataFrame transforms | Low-overhead streaming scan, fast null/duplicate audits, group distributions |
| `polars-runtime-32` | 2.2.0 | Polars runtime | Required backend installed with Polars |
| `duckdb` | 2.0.1 | Embedded analytical SQL | Memory- and thread-capped in-memory queries directly over Parquet |

All packages were installed using cache redirection to avoid exhausting tight system drive headroom.
