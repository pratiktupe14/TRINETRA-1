"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.14 Source Code Intelligence & Repair."""

from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats
from shield_rca.v3.source_code_intelligence import SourceCodeIntelligenceService
from shield_rca.v3.source_code_intelligence.advisory_and_repair import get_repair_catalog
from shield_rca.v3.source_code_intelligence.inventory_and_sbom import get_language_registry
from shield_rca.v3.source_code_intelligence.privacy import redact_data

v3_sci_router = APIRouter(
    prefix="/api/v3/source-code-intelligence",
    tags=["V3 Source Code Intelligence & Governed Repair"],
)

_ALLOWED_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


def _svc() -> SourceCodeIntelligenceService:
    return SourceCodeIntelligenceService()


class RegisterProjectReq(BaseModel):
    name: str
    language: str = "python"


class ProposeRepairReq(BaseModel):
    project_id: str
    template_id: str = "TPL_NULL_HANDLING"


class PlanTransitionReq(BaseModel):
    plan_id: str
    operator: str = "human_reviewer"


@v3_sci_router.get("/overview")
async def sci_overview():
    return redact_data(_svc().get_overview())


@v3_sci_router.get("/languages")
async def sci_languages():
    return {"items": get_language_registry()}


@v3_sci_router.get("/projects")
async def sci_projects():
    return {"items": _svc().db.list_projects()}


@v3_sci_router.post("/projects/register")
async def sci_register_project(body: RegisterProjectReq):
    try:
        return _svc().register_demo_fixture_project(name=body.name, language=body.language)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_sci_router.get("/dependencies")
async def sci_dependencies(project_id: str | None = None):
    return {"items": _svc().db.list_dependencies(project_id)}


@v3_sci_router.get("/sbom/{project_id}")
async def sci_sbom(project_id: str, fmt: str = "cyclonedx"):
    try:
        return _svc().get_sbom(project_id, fmt="spdx" if fmt.lower() == "spdx" else "cyclonedx")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@v3_sci_router.get("/advisories")
async def sci_advisories():
    return {"items": _svc().db.list_advisories()}


@v3_sci_router.get("/repair-catalog")
async def sci_repair_catalog():
    return {"items": [t.model_dump() for t in get_repair_catalog()]}


@v3_sci_router.get("/repair-plans")
async def sci_repair_plans():
    return {"items": redact_data(_svc().db.list_plans())}


@v3_sci_router.post("/repair-plans/propose")
async def sci_propose_repair(body: ProposeRepairReq):
    try:
        return redact_data(_svc().propose_fixture_repair(project_id=body.project_id, template_id=body.template_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_sci_router.post("/repair-plans/{action}")
async def sci_transition_plan(action: str, body: PlanTransitionReq):
    if action not in {"approve", "reject", "apply", "rollback"}:
        raise HTTPException(status_code=400, detail=f"Unsupported action: {action}")
    try:
        return redact_data(_svc().transition_plan(body.plan_id, action, operator=body.operator))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_sci_router.get("/experiments")
async def sci_experiments():
    return {"items": _svc().db.list_experiments()}


@v3_sci_router.get("/audit")
async def sci_audit():
    return {"items": _svc().db.list_audit(limit=150)}


@v3_sci_router.get("/export-formats")
async def sci_export_formats():
    base = get_supported_formats()
    return {**base, "specialized": ["markdown", "diff", "cyclonedx", "spdx"]}


@v3_sci_router.get("/export/{fmt}")
async def sci_export(fmt: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    svc = _svc()
    if f == "markdown":
        lines = ["# TRINETRA Phase 9.14 SC01-SC40 Export", ""]
        for r in svc.db.list_experiments():
            lines.append(f"- `{r['id']}` ({r['group']}): **{r['status']}** — {r['title']}")
        return PlainTextResponse("\n".join(lines), media_type="text/markdown")
    if f == "diff":
        plans = svc.db.list_plans()
        diff_txt = plans[0].get("preview", {}).get("unified_diff_raw", "# no proposals yet") if plans else "# no proposals yet"
        return PlainTextResponse(diff_txt, media_type="text/plain")
    if f not in _ALLOWED_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    ov = os.getenv("TRINETRA_SCI_EXPORT_DIR", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_export_root; root = Path(ov) if ov else get_default_export_root("phase9_14")
    root.mkdir(parents=True, exist_ok=True)
    out_path = root / f"sci_sc01_sc40.{f}"
    res = export_rows(
        svc.db.list_experiments() or [{"note": "empty"}],
        fmt=f,
        out_path=out_path,
        allowed_roots=[root],
        redact=True,
        title="TRINETRA Phase 9.14 Source Code Intelligence SC01-SC40",
        source_id="source_code_intelligence",
        dataset_version="sci-v3.14",
    )
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)


@v3_sci_router.post("/execute-host")
async def sci_execute_host_blocked(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(status_code=403, detail={"status": "BLOCKED_BY_ENVIRONMENT", "reason": "Production repository patching and host execution are strictly disabled."})
