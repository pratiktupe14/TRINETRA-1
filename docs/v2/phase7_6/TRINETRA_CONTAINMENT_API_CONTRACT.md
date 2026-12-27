# TRINETRA v2.0 — Containment API Contract (Phase 7.6)

Base prefix: `/api/v1/containment` (`configs/api/containment_routes.py`, mounted in `configs/api/main.py`).

## Read-Only GET Endpoints (`9`)
- `GET /overview`
- `GET /endpoints`
- `GET /providers`
- `GET /trust`
- `GET /proposals`
- `GET /lifecycle`
- `GET /recovery-assessments`
- `GET /reintegrations`
- `GET /audit`

## Operator-Authenticated POST Endpoints (`7`, require `X-TRINETRA-Token`, `HTTP 401` unauthenticated)
- `POST /providers/discover`
- `POST /endpoints/enroll` (`HTTP 403` when `owner_authorized=false`)
- `POST /endpoints/{ep_id}/revoke`
- `POST /trust/assess`
- `POST /proposals`
- `POST /simulate`
- `POST /recovery/assess`
