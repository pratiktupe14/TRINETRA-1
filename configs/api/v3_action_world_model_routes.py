"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.9F Action-Conditioned World Model.

Namespace: /api/v3/action-world-model
- Strictly read-only/advisory research API.
- Sensitive exports require X-TRINETRA-Token / Bearer (HTTP 401).
- Zero arbitrary filesystem paths, raw SQL, host commands, or remediation execution.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse

from api.security import verify_sensitive_operator_token
from shield_rca.v3.action_conditioned_world_model.action_registry import get_action_spec
from shield_rca.v3.action_conditioned_world_model.service import ActionWorldModelService
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats

v3_acwm_router = APIRouter(
    prefix="/api/v3/action-world-model",
    tags=["V3 Action-Conditioned World Model & Recovery"],
)

_ALLOWED_EXPORT_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


def _svc() -> ActionWorldModelService:
    return ActionWorldModelService()


@v3_acwm_router.get("/overview")
async def acwm_overview():
    return _svc().get_overview()


@v3_acwm_router.get("/actions")
async def acwm_actions():
    return {"items": _svc().get_actions()}


@v3_acwm_router.get("/actions/{action_id}")
async def acwm_action_detail(action_id: str):
    try:
        return get_action_spec(action_id).model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@v3_acwm_router.get("/scenarios")
async def acwm_scenarios():
    return {"items": _svc().get_scenarios()}


@v3_acwm_router.get("/leaderboard")
async def acwm_leaderboard():
    return _svc().get_leaderboard()


@v3_acwm_router.get("/counterfactuals")
async def acwm_counterfactuals(scenario_id: str | None = Query(default=None)):
    items = _svc().get_counterfactuals()
    if scenario_id:
        items = [x for x in items if x.get("scenario_id") == scenario_id]
    return {"items": items}


@v3_acwm_router.get("/recommendations")
async def acwm_recommendations():
    return {"items": _svc().get_recommendations(), "guardian_required": True, "remediation_authorized": False}


@v3_acwm_router.get("/digital-twin")
async def acwm_digital_twin():
    return _svc().get_digital_twin()


@v3_acwm_router.get("/advisory")
async def acwm_advisory():
    return _svc().get_advisory()


@v3_acwm_router.get("/experiments")
async def acwm_experiments():
    return {"items": _svc().get_experiments()}


@v3_acwm_router.get("/export-formats")
async def acwm_export_formats():
    return get_supported_formats()


@v3_acwm_router.get("/export/{fmt}")
async def acwm_export(fmt: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    if f not in _ALLOWED_EXPORT_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    rows = _svc().get_counterfactuals()
    ov = os.getenv("TRINETRA_ACWM_EXPORT_DIR", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_export_root; export_root = Path(ov) if ov else get_default_export_root("phase9_9/phase9_9F")
    export_root.mkdir(parents=True, exist_ok=True)
    out_path = export_root / f"acwm_counterfactuals.{f}"
    res = export_rows(
        rows, fmt=f, out_path=out_path, allowed_roots=[export_root], redact=True,
        title="TRINETRA Phase 9.9F Action-Conditioned Counterfactual Results",
        source_id="action_conditioned_world_model", dataset_version="acwm-v3.9f",
    )
    if res.get("status") == "DEPENDENCY_MISSING":
        raise HTTPException(status_code=501, detail=res)
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)


@v3_acwm_router.post("/execute")
async def acwm_execute_blocked(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(
        status_code=403,
        detail={"status": "BLOCKED_BY_POLICY", "reason": "SAFE_MODE=True; host execution disabled in Phase 9.9F.", "guardian_required": True},
    )
