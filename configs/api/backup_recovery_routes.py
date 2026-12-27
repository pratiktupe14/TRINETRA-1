"""Versioned FastAPI Routes for TRINETRA v2.0 Phase 7.7 Backup & Data Recovery.

- Authorized scopes only; zero automatic backup deletion; zero cloud uploads.
- All mutating endpoints enforce mandatory local operator token auth (`HTTP 401`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v2.backup_recovery import (
    DataRecoveryPlan,
    ProtectionScope,
    get_backup_recovery_service,
)

backup_recovery_router = APIRouter(prefix="/api/v1/backup-recovery", tags=["Backup & Recovery v2.0"])


def _require_operator_token(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")


class RegisterScopeBody(BaseModel):
    scope: ProtectionScope
    owner_authorized: bool = False


class RunBackupBody(BaseModel):
    scope_id: str


class AssessRansomwareBody(BaseModel):
    scope_id: str
    modifications: int = 0
    renames: int = 0
    deletions: int = 0
    evidence_refs: list[str] = []
    provider_confirmed_threat: bool = False


class ExecuteRestoreBody(BaseModel):
    plan: DataRecoveryPlan
    expected_plan_hash: str
    simulate_failure: bool = False


@backup_recovery_router.get("/overview")
async def get_overview():
    return get_backup_recovery_service().get_overview()


@backup_recovery_router.get("/scopes")
async def list_scopes(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_backup_recovery_service().store.list_scopes(limit=limit)}


@backup_recovery_router.get("/providers")
async def list_providers():
    from shield_rca.v2.backup_recovery import discover_backup_providers
    return {"items": discover_backup_providers()}


@backup_recovery_router.get("/backups")
async def list_backups(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_backup_recovery_service().store.list_backups(limit=limit)}


@backup_recovery_router.get("/recovery-points")
async def list_recovery_points(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_backup_recovery_service().store.list_recovery_points(limit=limit)}


@backup_recovery_router.get("/ransomware-assessments")
async def list_assessments(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_backup_recovery_service().store.list_assessments(limit=limit)}


@backup_recovery_router.get("/plans")
async def list_plans(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_backup_recovery_service().store.list_plans(limit=limit)}


@backup_recovery_router.get("/restorations")
async def list_restorations(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_backup_recovery_service().store.list_restorations(limit=limit)}


@backup_recovery_router.get("/audit")
async def list_audit(limit: int = Query(default=200, ge=1, le=500)):
    return {"items": get_backup_recovery_service().store.list_audit(limit=limit)}


@backup_recovery_router.post("/scopes/register", dependencies=[Depends(_require_operator_token)])
async def register_scope(body: RegisterScopeBody):
    try:
        return get_backup_recovery_service().register_scope(body.scope, owner_authorized=body.owner_authorized)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@backup_recovery_router.post("/backups/run", dependencies=[Depends(_require_operator_token)])
async def run_backup(body: RunBackupBody):
    try:
        return get_backup_recovery_service().run_backup(body.scope_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@backup_recovery_router.post("/ransomware/assess", dependencies=[Depends(_require_operator_token)])
async def assess_ransomware(body: AssessRansomwareBody):
    return get_backup_recovery_service().assess_ransomware(
        body.scope_id,
        modifications=body.modifications,
        renames=body.renames,
        deletions=body.deletions,
        evidence_refs=body.evidence_refs,
        provider_confirmed_threat=body.provider_confirmed_threat,
    )


@backup_recovery_router.post("/restore/execute", dependencies=[Depends(_require_operator_token)])
async def execute_restore(body: ExecuteRestoreBody):
    return get_backup_recovery_service().execute_restoration(
        body.plan,
        expected_plan_hash=body.expected_plan_hash,
        simulate_failure=body.simulate_failure,
    )
