# TRINETRA v2.0 — Code Security API Contract (Phase 7.4)

Base prefix: `/api/v1/code-security` (`configs/api/code_security_routes.py`, mounted in `configs/api/main.py`).

## Read-Only GET Endpoints (`12`)
- `GET /overview`
- `GET /repositories`
- `GET /scanners`
- `GET /findings` (`?repo_id=&severity=&limit=`)
- `GET /findings/{finding_id}`
- `GET /dependencies`
- `GET /secrets` (strictly `[REDACTED]` + SHA-256 fingerprint)
- `GET /sboms`
- `GET /patches`
- `GET /repairs`
- `GET /rollbacks`
- `GET /audit`

## Operator-Authenticated POST Endpoints (`5`, require `X-TRINETRA-Token`, `HTTP 401` unauthenticated)
- `POST /repositories/register` (enforces `authorized=true`, else `HTTP 403`)
- `POST /scan`
- `POST /patches/propose`
- `POST /repairs/validate-isolated`
- `POST /repairs/{patch_id}/rollback`
