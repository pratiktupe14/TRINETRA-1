"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.5 / 9.5.1 Network Intelligence.

Namespace: /api/v3/network-intelligence
- Live collection is strictly COLLECTION_DISABLED by default.
- ALL mutations and export downloads enforce mandatory local operator token (HTTP 401)
  and server-derived operator identity.
- Opaque export IDs only; zero arbitrary file paths, raw SQL, active scanning, or host remediation.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from api.security import verify_sensitive_operator_token
from shield_rca.v3.network_intelligence.service import NetworkIntelligenceV3Service
from shield_rca.v3.network_intelligence.universal_viewer import get_supported_formats

v3_network_intel_router = APIRouter(
    prefix="/api/v3/network-intelligence",
    tags=["V3 Network Intelligence"],
)


def _require_operator_token(request: Request) -> str:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    return "authenticated_local_operator"


def _dataset_root() -> Path | None:
    env = os.getenv("TRINETRA_DATASET_ROOT", "").strip()
    if env:
        p = Path(env)
        return p if p.exists() else None
    from shield_rca.v3.core.portable_paths import get_default_dataset_root; default = get_default_dataset_root()
    return default if default.exists() else None


def _db_path() -> Path | None:
    ov = os.getenv("TRINETRA_NETWORK_V3_DB_PATH", "").strip()
    return Path(ov) if ov else None


def _svc() -> NetworkIntelligenceV3Service:
    return NetworkIntelligenceV3Service(_dataset_root(), db_path=_db_path())


class NetAuthCreateRequest(BaseModel):
    mode: str = Field(default="OFFLINE_DATASET", max_length=40)
    approved_source: str = Field(..., min_length=2, max_length=120)
    scope: str = Field(..., min_length=2, max_length=160)
    metadata_categories: list[str] = Field(..., min_length=1, max_length=8)
    purpose: str = Field(..., min_length=3, max_length=300)
    expires_in_hours: int = Field(default=24, ge=1, le=720)


class NetAuthTransitionRequest(BaseModel):
    target_state: str = Field(..., min_length=3, max_length=24)
    rationale: str = Field(default="", max_length=250)


class NetReplayRequest(BaseModel):
    source_id: str = Field(..., pattern="^(lanl_flows|lanl_dns|ctu13_scenario1|benign_fixture)$")
    max_lines: int = Field(default=500, ge=10, le=2000)


class NetExportRequest(BaseModel):
    dataset: str = Field(..., pattern="^(devices|edges|windows|dns|anomalies|risks|sources|audit)$")
    fmt: str = Field(..., pattern="^(csv|json|jsonl|tsv|parquet|xlsx|html|txt|log|pdf)$")
    redact: bool = Field(default=True)
    search: str = Field(default="", max_length=80)
    selected_columns: list[str] | None = Field(default=None, max_length=40)
    include_headers: bool = Field(default=True)
    delimiter: str | None = Field(default=None, max_length=2)
    encoding: str = Field(default="utf-8", pattern="^(utf-8|utf-8-sig)$")


@v3_network_intel_router.get("/overview")
async def neti_overview():
    return _svc().get_overview()


@v3_network_intel_router.get("/sources")
async def neti_sources():
    return {"items": _svc().repo.list_sources()}


@v3_network_intel_router.post("/sources/refresh")
async def neti_refresh_sources(request: Request):
    actor = _require_operator_token(request)
    svc = _svc()
    items = svc.refresh_sources()
    svc.repo.record_audit("NET_SOURCES_REFRESHED", actor, f"Refreshed {len(items)} sources")
    return {"items": items}


@v3_network_intel_router.get("/authorizations")
async def neti_list_auths():
    return {"items": _svc().repo.list_authorizations()}


@v3_network_intel_router.post("/authorizations")
async def neti_create_auth(body: NetAuthCreateRequest, request: Request):
    actor = _require_operator_token(request)
    try:
        return _svc().create_auth(
            operator=actor,
            mode=body.mode,
            approved_source=body.approved_source,
            scope=body.scope,
            metadata_categories=body.metadata_categories,
            purpose=body.purpose,
            expires_in_hours=body.expires_in_hours,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_network_intel_router.post("/authorizations/{authorization_id}/transition")
async def neti_transition_auth(authorization_id: str, body: NetAuthTransitionRequest, request: Request):
    actor = _require_operator_token(request)
    try:
        return _svc().transition_auth(authorization_id, body.target_state, actor, body.rationale)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_network_intel_router.post("/replay")
async def neti_run_replay(body: NetReplayRequest, request: Request):
    actor = _require_operator_token(request)
    try:
        return _svc().run_authorized_replay(source_id=body.source_id, operator=actor, max_lines=body.max_lines)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_network_intel_router.get("/windows")
async def neti_windows(
    source_id: str = Query(default="", max_length=60),
    window_seconds: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
):
    return {"items": _svc().repo.list_flow_windows(source_id=source_id, window_seconds=window_seconds, limit=limit)}


@v3_network_intel_router.get("/devices")
async def neti_devices(
    search: str = Query(default="", max_length=80),
    classification: str = Query(default="", max_length=40),
    limit: int = Query(default=60, ge=1, le=200),
):
    return _svc().repo.list_devices(search=search, classification=classification, limit=limit)


@v3_network_intel_router.get("/topology")
async def neti_topology(limit: int = Query(default=80, ge=1, le=200)):
    svc = _svc()
    return {"nodes": svc.repo.list_devices(limit=limit)["items"], "edges": svc.repo.list_edges(limit=limit)}


@v3_network_intel_router.get("/dns")
async def neti_dns(limit: int = Query(default=50, ge=1, le=200)):
    return {"items": _svc().repo.list_table("net_dns_aggregates", "created_at", limit=limit)}


@v3_network_intel_router.get("/health")
async def neti_health(limit: int = Query(default=30, ge=1, le=100)):
    return {"items": _svc().repo.list_table("net_health_snapshots", "observed_at", limit=limit)}


@v3_network_intel_router.get("/baselines")
async def neti_baselines(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_table("net_baselines", "updated_at", limit=limit)}


@v3_network_intel_router.get("/anomalies")
async def neti_anomalies(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_table("net_anomalies", "created_at", limit=limit)}


@v3_network_intel_router.get("/risks")
async def neti_risks(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_table("net_risk_assessments", "created_at", limit=limit)}


@v3_network_intel_router.get("/correlations")
async def neti_correlations(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_table("net_correlations", "created_at", limit=limit)}


@v3_network_intel_router.get("/digital-twin")
async def neti_digital_twin(limit: int = Query(default=10, ge=1, le=50)):
    return {"items": _svc().repo.list_table("net_twin_snapshots", "created_at", limit=limit)}


@v3_network_intel_router.get("/replays")
async def neti_replays(limit: int = Query(default=30, ge=1, le=100)):
    return {"items": _svc().repo.list_table("net_replay_runs", "created_at", limit=limit)}


@v3_network_intel_router.get("/compatibility")
async def neti_compatibility():
    svc = _svc()
    return {
        "detection_engine": svc.get_detection_compatibility(),
        "threat_intelligence_kg": svc.get_ti_kg_context(),
        "world_model": svc.get_world_model_compat(),
    }


@v3_network_intel_router.get("/compatibility/features")
async def neti_compatibility_features():
    return {"items": _svc().get_feature_compatibility_matrix()}


@v3_network_intel_router.get("/cyberheal-advisories")
async def neti_cyberheal_advisories():
    return {"items": _svc().get_cyberheal_advisories()}


@v3_network_intel_router.get("/privacy")
async def neti_privacy():
    return _svc().get_privacy_policy()


@v3_network_intel_router.get("/viewer/formats")
async def neti_viewer_formats():
    return get_supported_formats()


@v3_network_intel_router.get("/viewer/matrix")
async def neti_viewer_matrix():
    return {"items": _svc().get_conversion_matrix()}


@v3_network_intel_router.get("/viewer/compare")
async def neti_viewer_compare(
    dataset_a: str = Query(default="devices", pattern="^(devices|edges|windows|dns|anomalies|risks|sources|audit)$"),
    dataset_b: str = Query(default="edges", pattern="^(devices|edges|windows|dns|anomalies|risks|sources|audit)$"),
):
    return _svc().compare_viewer_datasets(dataset_a, dataset_b)


@v3_network_intel_router.get("/viewer/data")
async def neti_viewer_data(
    dataset: str = Query(default="devices", pattern="^(devices|edges|windows|dns|anomalies|risks|sources|audit)$"),
    search: str = Query(default="", max_length=80),
    sort_by: str = Query(default="", max_length=60),
    sort_desc: bool = Query(default=False),
    page: int = Query(default=1, ge=1, le=1000),
    page_size: int = Query(default=25, ge=1, le=200),
    filter_col: str = Query(default="", max_length=60),
    filter_op: str = Query(default="contains", pattern="^(contains|eq|gt|lt|is_null)$"),
    filter_val: str = Query(default="", max_length=80),
):
    return _svc().get_viewer_dataset(
        dataset=dataset,
        search=search,
        sort_by=sort_by,
        sort_desc=sort_desc,
        page=page,
        page_size=page_size,
        filter_col=filter_col,
        filter_op=filter_op,
        filter_val=filter_val,
    )


@v3_network_intel_router.post("/viewer/export")
async def neti_viewer_export(body: NetExportRequest, request: Request):
    actor = _require_operator_token(request)
    try:
        return _svc().export_viewer_dataset(
            dataset=body.dataset,
            fmt=body.fmt,
            operator=actor,
            redact=body.redact,
            search=body.search,
            selected_columns=body.selected_columns,
            include_headers=body.include_headers,
            delimiter=body.delimiter,
            encoding=body.encoding,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_network_intel_router.get("/viewer/download/{export_id}")
async def neti_viewer_download(export_id: str, request: Request):
    _require_operator_token(request)
    try:
        target, fmt = _svc().resolve_export_file(export_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(path=str(target), filename=f"trinetra_export_{export_id}.{fmt}", media_type="application/octet-stream")


@v3_network_intel_router.get("/exports")
async def neti_exports(limit: int = Query(default=30, ge=1, le=100)):
    return {"items": _svc().repo.list_table("net_export_history", "created_at", limit=limit)}


@v3_network_intel_router.get("/audit")
async def neti_audit(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_audit(limit=limit)}
