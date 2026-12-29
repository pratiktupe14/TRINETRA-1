# Phase 9.9E API Surface & Auth Security

Namespace: `/api/v3/predictive-world-model`

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| GET | `/phase9-9e/summary` | Read-only research | Overview, ensemble weights, calibration, DB/Parquet, safety flags |
| GET | `/phase9-9e/early-warnings` | Read-only research | Step/episode early-warning results (`?dataset_id=` filter) |
| GET | `/phase9-9e/uncertainty` | Read-only research | Conformal 80/90/95%, Brier/ECE, bootstrap CIs, PSI, missing20 |
| GET | `/phase9-9e/attribution` | Read-only research | 280-D feature-group decomposition & seed Spearman stability |
| GET | `/phase9-9e/digital-twin` | Read-only research | OBSERVED vs PREDICTED snapshot & hard-negative guard |
| GET | `/phase9-9e/advisories` | Read-only research | 14-role CyberHeal advisory packets (remediation disabled) |
| GET | `/phase9-9e/export/{fmt}` | **Mandatory `X-TRINETRA-Token` / Bearer (HTTP 401)** | Allowlisted redacted exports (`csv,tsv,json,jsonl,xlsx,parquet,txt,html,pdf`) |
| POST | `/training/lock` | **Mandatory HTTP 401** -> HTTP 409 | Read-only / GPU training lock guard |

Zero arbitrary filesystem paths or raw SQL exposed.
