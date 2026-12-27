# TRINETRA Phase 7.1 — Endpoint Intelligence API Contract

Prefix: `/api/v1/endpoint` (`configs/api/endpoint_routes.py`)

## Read-Only GET Endpoints
`GET /status`, `/overview`, `/devices`, `/processes`, `/processes/tree`, `/services`, `/resources`, `/connections`, `/software`, `/posture`, `/fim/roots`, `/fim/events`, `/events`, `/anomalies`, `/correlate`

## Authenticated Mutating / Control Endpoints (`HTTP 401` without valid local operator token)
- `POST /collect-once`
- `POST /start`
- `POST /stop`
- `POST /fim/roots` (also requires `authorized=true`, else `HTTP 403`)
- `POST /fim/scan`
