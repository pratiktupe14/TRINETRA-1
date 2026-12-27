# TRINETRA Phase 7.3 — Firewall API Contract

Prefix: `/api/v1/firewall` (`configs/api/firewall_routes.py`)

## Read-Only GET Endpoints
`GET /overview`, `/profiles`, `/rules`, `/baselines`, `/drift`, `/recommendations`, `/managed-rules`, `/verifications`, `/rollbacks`, `/audit`

## Authenticated Mutating POST Endpoints (`HTTP 401` without valid operator token)
`POST /discover`, `/baselines/capture`, `/recommendations/propose`, `/managed-rules/simulate`, `/managed-rules/{rule_id}/expire`, `/managed-rules/{rule_id}/rollback`
