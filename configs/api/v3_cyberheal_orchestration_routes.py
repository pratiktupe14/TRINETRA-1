"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.10 CyberHeal Orchestration.

Namespace: /api/v3/cyberheal-orchestration
- Strict auth (HTTP 401) on sensitive exports & blocked execution endpoint (HTTP 403).
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v3.cyberheal_orchestration.interactive_store import InteractiveWorkflowStore
from shield_rca.v3.cyberheal_orchestration.service import CyberHealOrchestrationService
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats

v3_cho_router = APIRouter(
    prefix="/api/v3/cyberheal-orchestration",
    tags=["V3 CyberHeal Multi-Agent Orchestration"],
)

_ALLOWED_EXPORT_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


def _svc() -> CyberHealOrchestrationService:
    return CyberHealOrchestrationService()


@v3_cho_router.get("/overview")
async def cho_overview():
    return _svc().get_overview()


@v3_cho_router.get("/agents")
async def cho_agents():
    return {"items": _svc().get_agents()}


@v3_cho_router.get("/workflows")
async def cho_workflows():
    return {"items": _svc().get_workflows()}


@v3_cho_router.get("/messages")
async def cho_messages():
    return {"items": _svc().get_messages()}


@v3_cho_router.get("/learning")
async def cho_learning():
    return {"items": _svc().get_learning()}


@v3_cho_router.get("/experiments")
async def cho_experiments():
    return {"items": _svc().get_experiments()}


@v3_cho_router.get("/export-formats")
async def cho_export_formats():
    return get_supported_formats()


@v3_cho_router.get("/export/{fmt}")
async def cho_export(fmt: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    if f not in _ALLOWED_EXPORT_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    rows = [
        {k: v for k, v in w.items() if k not in ("rollback", "learning")}
        for w in _svc().get_workflows()
    ]
    ov = os.getenv("TRINETRA_CHO_EXPORT_DIR", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_export_root; export_root = Path(ov) if ov else get_default_export_root("phase9_10")
    export_root.mkdir(parents=True, exist_ok=True)
    out_path = export_root / f"cyberheal_orchestration_s01_s30.{f}"
    res = export_rows(
        rows, fmt=f, out_path=out_path, allowed_roots=[export_root], redact=True,
        title="TRINETRA Phase 9.10 CyberHeal Orchestration Scenarios",
        source_id="cyberheal_orchestration", dataset_version="cho-v3.10",
    )
    if res.get("status") == "DEPENDENCY_MISSING":
        raise HTTPException(status_code=501, detail=res)
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)


class CreateWorkflowReq(BaseModel):
    scenario_id: str = "F05"
    action_id: str = "RESTORE_FIXTURE_BACKUP"


class OperatorActionReq(BaseModel):
    operator: str = "verified_operator"
    reason: str = ""
    force_verify_fail: bool = False


def _istore() -> InteractiveWorkflowStore:
    return InteractiveWorkflowStore()


@v3_cho_router.get("/interactive")
async def cho_interactive_list():
    return {"items": _istore().list_all()}


@v3_cho_router.post("/interactive/create")
async def cho_interactive_create(body: CreateWorkflowReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    return _istore().create(scenario_id=body.scenario_id, action_id=body.action_id)


@v3_cho_router.post("/interactive/{wf_id}/approve")
async def cho_interactive_approve(wf_id: str, body: OperatorActionReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    try:
        return _istore().approve(wf_id, operator=body.operator)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Workflow not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@v3_cho_router.post("/interactive/{wf_id}/reject")
async def cho_interactive_reject(wf_id: str, body: OperatorActionReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    try:
        return _istore().reject(wf_id, operator=body.operator, reason=body.reason)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Workflow not found.") from exc


@v3_cho_router.post("/interactive/{wf_id}/revoke")
async def cho_interactive_revoke(wf_id: str, body: OperatorActionReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    try:
        return _istore().revoke(wf_id, operator=body.operator)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Workflow not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@v3_cho_router.post("/interactive/{wf_id}/execute-fixture")
async def cho_interactive_exec(wf_id: str, body: OperatorActionReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    try:
        return _istore().execute_fixture(wf_id, force_verify_fail=body.force_verify_fail)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Workflow not found.") from exc


@v3_cho_router.post("/interactive/{wf_id}/rollback")
async def cho_interactive_rollback(wf_id: str, body: OperatorActionReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    try:
        return _istore().rollback(wf_id, operator=body.operator)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Workflow not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@v3_cho_router.post("/execute-host")
async def cho_execute_host_blocked(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(
        status_code=403,
        detail={"status": "BLOCKED_BY_ENVIRONMENT", "reason": "Physical-host remediation is strictly disabled.", "guardian_required": True},
    )
