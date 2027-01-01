"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.18.2 + 9.19 Validation Lab."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats
from shield_rca.v3.validation_lab import ValidationLabService

v3_lab_router = APIRouter(
    prefix="/api/v3/validation-lab",
    tags=["V3 Isolated Validation & Recovery Lab"],
)

_ALLOWED_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


def _svc() -> ValidationLabService:
    return ValidationLabService()


class FixtureReq(BaseModel):
    scenario_type: str = "config_json"


@v3_lab_router.get("/overview")
async def lab_overview():
    return _svc().get_overview()


@v3_lab_router.get("/providers")
async def lab_providers():
    return {"items": _svc().get_providers()}


@v3_lab_router.get("/guests")
async def lab_guests():
    return {"items": _svc().get_guests()}


@v3_lab_router.get("/snapshots")
async def lab_snapshots():
    return {"items": _svc().get_snapshots()}


@v3_lab_router.get("/reuse-matrix")
async def lab_reuse():
    return {"items": _svc().get_reuse_matrix()}


@v3_lab_router.get("/reconciliation-p9182")
async def lab_recon():
    return _svc().get_reconciliation_p9182()


@v3_lab_router.get("/benchmarks")
async def lab_benchmarks():
    m = _svc()._manifest()
    return {"items": m.get("benchmarks", []), "metrics": m.get("metrics", {})}


@v3_lab_router.get("/recoveries")
async def lab_recoveries():
    return {"items": _svc().db.list_recoveries()}


@v3_lab_router.post("/fixtures/run")
async def lab_run_fixture(body: FixtureReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    try:
        return _svc().run_fixture(body.scenario_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_lab_router.get("/experiments")
async def lab_experiments():
    return {"items": _svc().db.list_experiments()}


@v3_lab_router.get("/audit")
async def lab_audit():
    return {"items": _svc().db.list_audit(limit=150)}


@v3_lab_router.post("/execute-guest")
async def lab_block_guest(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(status_code=403, detail={"status": "BLOCKED_AUTHORIZATION", "reason": "Guest VM execution requires an installed isolated provider and separate operator approval."})


@v3_lab_router.post("/execute-host")
async def lab_block_host(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(status_code=403, detail={"status": "BLOCKED_BY_POLICY", "reason": "Physical-host remediation is strictly disabled."})


@v3_lab_router.get("/export-formats")
async def lab_export_formats():
    return {**get_supported_formats(), "specialized": ["markdown"]}


@v3_lab_router.get("/export/{fmt}")
async def lab_export(fmt: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    svc = _svc()
    if f == "markdown":
        lines = ["# TRINETRA Phase 9.19 LAB01-LAB80 Export", ""]
        for r in svc.db.list_experiments():
            lines.append(f"- `{r['id']}` ({r['required_env']}): **{r['status']}** — {r['title']}")
        return PlainTextResponse("\n".join(lines), media_type="text/markdown")
    if f not in _ALLOWED_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    ov = os.getenv("TRINETRA_LAB_EXPORT_DIR", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_export_root; root = Path(ov) if ov else get_default_export_root("phase9_19")
    root.mkdir(parents=True, exist_ok=True)
    out_path = root / f"lab_01_80.{f}"
    res = export_rows(
        svc.db.list_experiments() or [{"note": "empty"}],
        fmt=f, out_path=out_path, allowed_roots=[root], redact=True,
        title="TRINETRA Phase 9.19 Validation Lab LAB01-LAB80",
        source_id="validation_lab", dataset_version="lab-v3.19",
    )
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)
