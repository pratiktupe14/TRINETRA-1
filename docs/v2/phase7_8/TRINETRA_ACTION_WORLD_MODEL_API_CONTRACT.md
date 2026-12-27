# TRINETRA v2.0 — Action World Model API Contract (Phase 7.8)

Base prefix: `/api/v1/action-world-model` (`configs/api/action_world_model_routes.py`, mounted in `configs/api/main.py`).

## Read-Only GET Endpoints (`8`)
- `GET /overview`, `/twin/schema`, `/experience/schema`, `/twins`, `/actions`, `/scenarios`, `/experiences`, `/evaluations`

## Operator-Authenticated POST Endpoints (`2`, require `X-TRINETRA-Token`, `HTTP 401` unauthenticated)
- `POST /lab/run`
- `POST /compare`
