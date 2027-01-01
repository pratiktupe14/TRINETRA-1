"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.9G Unified Predictive Intelligence."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from api.security import verify_sensitive_operator_token
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats
from shield_rca.v3.unified_predictive_intelligence.storage_and_service import UnifiedIntelligenceService

v3_upi_router = APIRouter(
    prefix="/api/v3/predictive-intelligence",
    tags=["V3 Unified Predictive Intelligence"],
)

_ALLOWED_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


def _svc() -> UnifiedIntelligenceService:
    return UnifiedIntelligenceService()


@v3_upi_router.get("/overview")
async def upi_overview():
    return _svc().get_overview()


@v3_upi_router.get("/models")
async def upi_models():
    return {"items": _svc().get_models()}


@v3_upi_router.get("/compatibility")
async def upi_compatibility():
    return {"items": _svc().get_compatibility()}


@v3_upi_router.get("/decisions")
async def upi_decisions():
    return {"items": _svc().get_decisions()}


@v3_upi_router.get("/experiments")
async def upi_experiments():
    return {"items": _svc().get_experiments()}


@v3_upi_router.get("/export-formats")
async def upi_export_formats():
    return get_supported_formats()


@v3_upi_router.get("/export/{fmt}")
async def upi_export(fmt: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    if f not in _ALLOWED_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    ov = os.getenv("TRINETRA_UPI_EXPORT_DIR", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_export_root; root = Path(ov) if ov else get_default_export_root("phase9_9/phase9_9G")
    root.mkdir(parents=True, exist_ok=True)
    out_path = root / f"unified_model_registry.{f}"
    res = export_rows(
        _svc().get_models(), fmt=f, out_path=out_path, allowed_roots=[root], redact=True,
        title="TRINETRA Phase 9.9G Unified Model Registry",
        source_id="unified_predictive_intelligence", dataset_version="upi-v3.9g",
    )
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)
