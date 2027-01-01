"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.13 Backup & Disaster Recovery."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v3.backup_disaster_recovery import BackupDisasterRecoveryService
from shield_rca.v3.backup_disaster_recovery.privacy_and_auth import redact_sensitive
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats

v3_bdr_router = APIRouter(
    prefix="/api/v3/backup-recovery",
    tags=["V3 Backup & Disaster Recovery"],
)

_ALLOWED_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


def _svc() -> BackupDisasterRecoveryService:
    return BackupDisasterRecoveryService()


class RegisterSourceReq(BaseModel):
    name: str
    source_type: str = "DOCUMENTS"


class CreateBackupReq(BaseModel):
    source_id: str
    backup_type: str = "FULL_BACKUP"
    encrypt: bool = False
    mutate_before: bool = False


class RequestRestoreReq(BaseModel):
    backup_id: str
    operator: str = "operator"


class RestoreTransitionReq(BaseModel):
    request_id: str
    operator: str = "human_reviewer"


@v3_bdr_router.get("/overview")
async def bdr_overview():
    return redact_sensitive(_svc().get_overview())


@v3_bdr_router.get("/readiness")
async def bdr_readiness():
    s = _svc()
    return {
        "readiness_321": s.repo_reg.assess_321_readiness(),
        "encryption": s.key_provider.metadata(),
        "scheduling_enabled_by_default": False,
        "host_execution_enabled": False,
    }


@v3_bdr_router.get("/sources")
async def bdr_sources():
    return {"items": _svc().db.list_sources()}


@v3_bdr_router.post("/sources/register")
async def bdr_register_source(body: RegisterSourceReq):
    try:
        return _svc().register_demo_source(name=body.name, source_type=body.source_type)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_bdr_router.get("/repositories")
async def bdr_repositories():
    s = _svc()
    return {"items": s.repo_reg.list_all(), "readiness_321": s.repo_reg.assess_321_readiness()}


@v3_bdr_router.get("/backups")
async def bdr_backups():
    return {"items": redact_sensitive(_svc().db.list_backups())}


@v3_bdr_router.post("/backups/create")
async def bdr_create_backup(body: CreateBackupReq):
    try:
        return redact_sensitive(_svc().create_interactive_backup(**body.model_dump()))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_bdr_router.get("/retention-preview")
async def bdr_retention_preview():
    return _svc().get_retention_preview()


@v3_bdr_router.get("/capacity-forecast")
async def bdr_capacity_forecast():
    return _svc().get_capacity_forecast()


@v3_bdr_router.get("/restore-requests")
async def bdr_restore_requests():
    return {"items": redact_sensitive(_svc().db.list_restore_reqs())}


@v3_bdr_router.post("/restore/request")
async def bdr_restore_request(body: RequestRestoreReq):
    return redact_sensitive(_svc().request_restore(backup_id=body.backup_id, operator=body.operator))


@v3_bdr_router.post("/restore/{action}")
async def bdr_restore_action(action: str, body: RestoreTransitionReq):
    if action not in {"approve", "reject", "execute", "rollback"}:
        raise HTTPException(status_code=400, detail=f"Unsupported restore action: {action}")
    try:
        return redact_sensitive(_svc().transition_restore(body.request_id, action, operator=body.operator))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_bdr_router.get("/experiments")
async def bdr_experiments():
    return {"items": _svc().db.list_experiments()}


@v3_bdr_router.get("/benchmarks")
async def bdr_benchmarks():
    m = _svc()._results_manifest()
    return {"items": m.get("benchmarks", []), "metrics": m.get("metrics", {})}


@v3_bdr_router.get("/digital-twin")
async def bdr_digital_twin():
    return _svc().get_digital_twin()


@v3_bdr_router.get("/audit")
async def bdr_audit():
    return {"items": _svc().db.list_audit(limit=150)}


@v3_bdr_router.get("/export-formats")
async def bdr_export_formats():
    return get_supported_formats()


@v3_bdr_router.get("/export/{fmt}")
async def bdr_export(fmt: str, request: Request, dataset: str = "experiments"):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    if f not in _ALLOWED_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    svc = _svc()
    if dataset == "backups":
        rows = redact_sensitive(svc.db.list_backups())
    elif dataset == "audit":
        rows = redact_sensitive(svc.db.list_audit(limit=200))
    else:
        rows = svc.db.list_experiments()
    ov = os.getenv("TRINETRA_BDR_EXPORT_DIR", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_export_root; root = Path(ov) if ov else get_default_export_root("phase9_13")
    root.mkdir(parents=True, exist_ok=True)
    out_path = root / f"bdr_{dataset}.{f}"
    res = export_rows(
        rows or [{"note": "empty"}],
        fmt=f,
        out_path=out_path,
        allowed_roots=[root],
        redact=True,
        title=f"TRINETRA Phase 9.13 Backup & DR ({dataset})",
        source_id="backup_disaster_recovery",
        dataset_version="bdr-v3.13",
    )
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)


@v3_bdr_router.post("/execute-host")
async def bdr_execute_host_blocked(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(status_code=403, detail={"status": "BLOCKED_BY_ENVIRONMENT", "reason": "Physical host backup/restore remediation is strictly disabled."})
