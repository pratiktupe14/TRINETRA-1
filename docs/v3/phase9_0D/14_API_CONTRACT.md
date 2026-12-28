# 14 — FastAPI Endpoint Contract (`/api/v3/data-engineering/*`)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v3/data-engineering/overview` | Read-only | Counts, stack summary, Parquet bytes, manifest status |
| `GET` | `/api/v3/data-engineering/schemas` | Read-only | 7 registered schemas (2 legacy isolated, 5 v3) |
| `GET` | `/api/v3/data-engineering/adapters` | Read-only | 30 dataset adapters (optional `?domain=` filter) |
| `GET` | `/api/v3/data-engineering/artifacts` | Read-only | Inventory of approved Parquet files in `12_processed/parquet` |
| `GET` | `/api/v3/data-engineering/quality` | Read-only | Polars lazy null/duplicate/completeness reports (max 20 files) |
| `GET` | `/api/v3/data-engineering/statistics` | Read-only | Domain counts, total rows, compression, EPSS scaler demo |
| `GET` | `/api/v3/data-engineering/provenance` | Read-only | Manifest lineage entries with SHA-256 hashes & timings |
| `GET` | `/api/v3/data-engineering/jobs` | Read-only | Recent job checkpoints from isolated `de_jobs.sqlite` |
| `GET` | `/api/v3/data-engineering/analytics/summary` | Read-only | Bounded DuckDB summary + optional Polars group-by |
| `POST` | `/api/v3/data-engineering/jobs/start` | `X-TRINETRA-Token` / Bearer (`401`) | Queue bounded processing job (refuses `NO_EXECUTION`) |
| `POST` | `/api/v3/data-engineering/jobs/{job_id}/pause` | `X-TRINETRA-Token` / Bearer (`401`) | Pause job checkpoint |
| `POST` | `/api/v3/data-engineering/jobs/{job_id}/resume` | `X-TRINETRA-Token` / Bearer (`401`) | Resume job checkpoint |
| `POST` | `/api/v3/data-engineering/jobs/{job_id}/cancel` | `X-TRINETRA-Token` / Bearer (`401`) | Cancel job checkpoint |

Total new route operations: **13 HTTP method-path pairs** (9 read-only + 4 operator-authenticated).
