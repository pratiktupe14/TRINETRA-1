# TRINETRA v2.0 — CyberHeal v2 API Contract (Phase 7.9)

Base prefix: `/api/v1/cyberheal-v2` (`configs/api/cyberheal_v2_routes.py`, mounted in `configs/api/main.py`).

## Read-Only GET Endpoints (`9`)
- `GET /overview`, `/capabilities`, `/scenarios`, `/incident-schema`, `/plan-schema`, `/incidents`, `/workflows`, `/learning`, `/audit`

## Operator-Authenticated POST Endpoints (`3`, require `X-TRINETRA-Token`, `HTTP 401` unauthenticated)
- `POST /emergency-stop`
- `POST /workflows/run`
- `POST /incidents`
