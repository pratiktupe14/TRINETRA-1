# TRINETRA v3.0 — Foundation API Contract (`/api/v3/foundation`)

Read-only (14 routes): `/health`, `/version`, `/config-summary`, `/resources`, `/resource-profiles`, `/capabilities`, `/feature-flags`, `/storage`, `/events`, `/datasets/summary`, `/datasets`, `/datasets/{dataset_id}`, `/jobs`, `/jobs/{job_id}`.

Authenticated bounded operations (3 routes, `HTTP 401` unauthenticated): `POST /datasets/refresh`, `POST /datasets/verify`, `POST /jobs/{job_id}/cancel`.
