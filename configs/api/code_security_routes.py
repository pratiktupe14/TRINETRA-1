"""Versioned FastAPI Routes for TRINETRA v2.0 Phase 7.4 Code Security & Secure Code Healing.

- Authorized local repositories only (explicit `authorized=true`).
- Secrets strictly redacted (`[REDACTED]` + SHA-256 fingerprint).
- Isolated Git repair validation only (never modifies source repo, never pushes/merges).
- All mutating endpoints enforce mandatory local operator token auth (`HTTP 401`).
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v2.code_security import get_code_security_service

code_security_router = APIRouter(prefix="/api/v1/code-security", tags=["Code Security v2.0"])


def _require_operator_token(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")


class RegisterRepoBody(BaseModel):
    display_name: str
    local_path: str
    authorized: bool = False


class ScanRepoBody(BaseModel):
    repo_id: str


class ProposePatchBody(BaseModel):
    finding_id: str


class ValidateIsolatedBody(BaseModel):
    patch_id: str
    workspace_dir: str
    approval_ref: str | None = None
    idempotency_key: str


class RollbackRepairBody(BaseModel):
    workspace_dir: str


@code_security_router.get("/overview")
async def get_overview():
    return get_code_security_service().get_overview()


@code_security_router.get("/repositories")
async def list_repositories():
    return {"items": get_code_security_service().store.list_repositories()}


@code_security_router.get("/scanners")
async def list_scanners():
    return {"items": get_code_security_service().get_overview()["scanners"]}


@code_security_router.get("/findings")
async def list_findings(
    repo_id: str = Query(default=""),
    severity: str = Query(default=""),
    limit: int = Query(default=200, ge=1, le=500),
):
    items = get_code_security_service().store.list_findings(limit=limit)
    if repo_id:
        items = [x for x in items if x.get("repo_id") == repo_id]
    if severity:
        items = [x for x in items if str(x.get("severity", "")).upper() == severity.upper()]
    return {"items": items}


@code_security_router.get("/findings/{finding_id}")
async def get_finding(finding_id: str):
    item = get_code_security_service().store.get_finding(finding_id)
    if not item:
        raise HTTPException(status_code=404, detail="Finding not found.")
    return item


@code_security_router.get("/dependencies")
async def list_dependencies(limit: int = Query(default=300, ge=1, le=1000)):
    return {"items": get_code_security_service().store.list_dependencies(limit=limit)}


@code_security_router.get("/secrets")
async def list_secrets(limit: int = Query(default=200, ge=1, le=500)):
    return {"items": get_code_security_service().store.list_secrets(limit=limit)}


@code_security_router.get("/sboms")
async def list_sboms(limit: int = Query(default=50, ge=1, le=200)):
    return {"items": get_code_security_service().store.list_sboms(limit=limit)}


@code_security_router.get("/patches")
async def list_patches(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_code_security_service().store.list_patches(limit=limit)}


@code_security_router.get("/repairs")
async def list_repairs(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_code_security_service().store.list_repair_runs(limit=limit)}


@code_security_router.get("/rollbacks")
async def list_rollbacks(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_code_security_service().store.list_rollbacks(limit=limit)}


@code_security_router.get("/audit")
async def list_audit(limit: int = Query(default=200, ge=1, le=500)):
    return {"items": get_code_security_service().store.list_audit(limit=limit)}


@code_security_router.post("/repositories/register", dependencies=[Depends(_require_operator_token)])
async def register_repository(body: RegisterRepoBody):
    try:
        return get_code_security_service().register_repository(
            body.display_name,
            body.local_path,
            authorized=body.authorized,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@code_security_router.post("/scan", dependencies=[Depends(_require_operator_token)])
async def scan_repository(body: ScanRepoBody):
    try:
        return get_code_security_service().scan_repository(body.repo_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@code_security_router.post("/patches/propose", dependencies=[Depends(_require_operator_token)])
async def propose_patch(body: ProposePatchBody):
    try:
        return get_code_security_service().propose_patch_for_finding(body.finding_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@code_security_router.post("/repairs/validate-isolated", dependencies=[Depends(_require_operator_token)])
async def validate_patch_isolated(body: ValidateIsolatedBody):
    try:
        return get_code_security_service().validate_patch_isolated(
            body.patch_id,
            Path(body.workspace_dir),
            approval_ref=body.approval_ref,
            idempotency_key=body.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@code_security_router.post("/repairs/{patch_id}/rollback", dependencies=[Depends(_require_operator_token)])
async def rollback_repair(patch_id: str, body: RollbackRepairBody):
    return get_code_security_service().rollback_repair(patch_id, Path(body.workspace_dir))
