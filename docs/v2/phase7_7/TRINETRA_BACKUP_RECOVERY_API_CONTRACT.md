# TRINETRA v2.0 — Backup & Recovery API Contract (Phase 7.7)

Base prefix: `/api/v1/backup-recovery` (`configs/api/backup_recovery_routes.py`, mounted in `configs/api/main.py`).

## Read-Only GET Endpoints (`9`)
- `GET /overview`, `/scopes`, `/providers`, `/backups`, `/recovery-points`, `/ransomware-assessments`, `/plans`, `/restorations`, `/audit`

## Operator-Authenticated POST Endpoints (`4`, require `X-TRINETRA-Token`, `HTTP 401` unauthenticated)
- `POST /scopes/register` (`HTTP 403` when `owner_authorized=false`)
- `POST /backups/run`
- `POST /ransomware/assess`
- `POST /restore/execute`
