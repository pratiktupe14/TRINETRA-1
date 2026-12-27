# TRINETRA v2.0 — System Recovery API Contract (Phase 7.5)

Base prefix: `/api/v1/system-recovery` (`configs/api/system_recovery_routes.py`, mounted in `configs/api/main.py`).

## Read-Only GET Endpoints (`11`)
- `GET /overview`
- `GET /observations`
- `GET /providers`
- `GET /os-adapters`
- `GET /applications`
- `GET /service-findings`
- `GET /config-baselines`
- `GET /diagnoses`
- `GET /proposals`
- `GET /executions`
- `GET /audit`

## Operator-Authenticated POST Endpoints (`7`, require `X-TRINETRA-Token`, `HTTP 401` unauthenticated)
- `POST /collect`
- `POST /providers/discover`
- `POST /applications/register` (`HTTP 403` when `authorized=false`)
- `POST /rca`
- `POST /dependencies/check`
- `POST /proposals`
- `POST /simulate`
