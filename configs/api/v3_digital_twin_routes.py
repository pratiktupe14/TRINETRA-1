"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.17 Unified Digital Twin."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v3.digital_twin import DigitalTwinService
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats

v3_udt_router = APIRouter(
    prefix="/api/v3/digital-twin",
    tags=["V3 Unified Cybersecurity Digital Twin"],
)

_ALLOWED_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


def _svc() -> DigitalTwinService:
    return DigitalTwinService()


class SimReq(BaseModel):
    scenario_id: str = "database_unavailable"
    target_entity_id: str = "db_sqlite_01"


@v3_udt_router.get("/overview")
async def udt_overview():
    return _svc().get_overview()


@v3_udt_router.get("/topology")
async def udt_topology():
    return _svc().get_topology()


@v3_udt_router.get("/snapshots")
async def udt_snapshots():
    return {"items": _svc().db.list_snapshots()}


@v3_udt_router.post("/snapshots/create")
async def udt_create_snapshot():
    return _svc().create_snapshot()


@v3_udt_router.get("/scenarios")
async def udt_scenarios():
    return {"items": _svc().get_scenarios()}


@v3_udt_router.get("/simulations")
async def udt_simulations():
    return {"items": _svc().db.list_simulations()}


@v3_udt_router.post("/simulations/run")
async def udt_run_sim(body: SimReq):
    try:
        return _svc().run_simulation(scenario_id=body.scenario_id, target_entity_id=body.target_entity_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_udt_router.get("/recovery-options")
async def udt_recovery_options():
    return {"items": _svc().get_recovery_options()}


@v3_udt_router.get("/prediction-overlay")
async def udt_prediction_overlay():
    return _svc().get_prediction_overlay()


@v3_udt_router.get("/benchmarks")
async def udt_benchmarks():
    m = _svc()._manifest()
    return {"items": m.get("benchmarks", []), "metrics": m.get("metrics", {})}


@v3_udt_router.get("/experiments")
async def udt_experiments():
    return {"items": _svc().db.list_experiments()}


@v3_udt_router.get("/audit")
async def udt_audit():
    return {"items": _svc().db.list_audit(limit=150)}


@v3_udt_router.get("/export-formats")
async def udt_export_formats():
    return {**get_supported_formats(), "specialized": ["markdown"]}


@v3_udt_router.get("/export/{fmt}")
async def udt_export(fmt: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    svc = _svc()
    if f == "markdown":
        lines = ["# TRINETRA Phase 9.17 DT01-DT60 Export", ""]
        for r in svc.db.list_experiments():
            lines.append(f"- `{r['id']}` ({r['evidence_class']}): **{r['status']}** — {r['title']}")
        return PlainTextResponse("\n".join(lines), media_type="text/markdown")
    if f not in _ALLOWED_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    ov = os.getenv("TRINETRA_UDT_EXPORT_DIR", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_export_root; root = Path(ov) if ov else get_default_export_root("phase9_17")
    root.mkdir(parents=True, exist_ok=True)
    out_path = root / f"udt_dt01_dt60.{f}"
    res = export_rows(
        svc.db.list_experiments() or [{"note": "empty"}],
        fmt=f,
        out_path=out_path,
        allowed_roots=[root],
        redact=True,
        title="TRINETRA Phase 9.17 Unified Digital Twin DT01-DT60",
        source_id="digital_twin",
        dataset_version="udt-v3.17",
    )
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)


@v3_udt_router.post("/execute-host")
async def udt_execute_host_blocked(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(status_code=403, detail={"status": "BLOCKED_BY_ENVIRONMENT", "reason": "Host execution from the Digital Twin is strictly disabled."})
