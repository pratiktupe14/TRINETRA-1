"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.0B Foundation.

Namespace: /api/v3/foundation
- Read-only metadata routes never hash full archives or trigger heavy scans.
- Mutating / bounded job routes enforce mandatory local operator token (`HTTP 401`).
- Static routes are registered before dynamic `{dataset_id}` / `{job_id}` routes.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from api.security import verify_sensitive_operator_token
from shield_rca.v3.core.exceptions import (
    V3FoundationError,
    V3JobError,
    V3JobNotFoundError,
    V3ResourceGuardError,
)
from shield_rca.v3.core.version import (
    CONFIG_SCHEMA_VERSION,
    CONTRACT_SCHEMA_VERSION,
    TRINETRA_V3_PHASE,
    TRINETRA_V3_VERSION,
)
from shield_rca.v3.infrastructure.runtime import get_v3_runtime

v3_foundation_router = APIRouter(prefix="/api/v3/foundation", tags=["V3 Platform Foundation"])


def _require_operator_token(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")


def _corr_id(request: Request) -> str:
    return request.headers.get("X-Request-ID") or f"v3_{uuid.uuid4().hex[:10]}"


class VerifyRequestBody(BaseModel):
    max_files: int = Field(default=10, ge=1, le=50)


@v3_foundation_router.get("/health")
async def foundation_health(request: Request):
    data = get_v3_runtime().get_health()
    data["correlation_id"] = _corr_id(request)
    return data


@v3_foundation_router.get("/version")
async def foundation_version():
    return {
        "version": TRINETRA_V3_VERSION,
        "phase": TRINETRA_V3_PHASE,
        "config_schema_version": CONFIG_SCHEMA_VERSION,
        "contract_schema_version": CONTRACT_SCHEMA_VERSION,
    }


@v3_foundation_router.get("/config-summary")
async def foundation_config_summary():
    rt = get_v3_runtime()
    return rt.config.to_sanitized_dict()


@v3_foundation_router.get("/resources")
async def foundation_resources(force_refresh: bool = Query(default=False)):
    rt = get_v3_runtime()
    return rt.resources.get_snapshot(force_refresh=force_refresh)


@v3_foundation_router.get("/resource-profiles")
async def foundation_resource_profiles():
    rt = get_v3_runtime()
    return {"items": rt.resources.evaluate_all_profiles()}


@v3_foundation_router.get("/capabilities")
async def foundation_capabilities(availability: str = Query(default="")):
    items = get_v3_runtime().get_capabilities()
    if availability.strip():
        av = availability.strip().upper()
        items = [c for c in items if c["availability"].upper() == av]
    return {"items": items, "total": len(items)}


@v3_foundation_router.get("/feature-flags")
async def foundation_feature_flags():
    items = get_v3_runtime().get_feature_flags()
    return {"items": items, "total": len(items)}


@v3_foundation_router.get("/storage")
async def foundation_storage():
    return get_v3_runtime().get_storage_overview()


@v3_foundation_router.get("/events")
async def foundation_events(limit: int = Query(default=50, ge=1, le=200)):
    return {"items": get_v3_runtime().events.recent(limit=limit)}


# Fixed /datasets/summary BEFORE dynamic /datasets/{dataset_id}
@v3_foundation_router.get("/datasets/summary")
async def foundation_datasets_summary():
    return get_v3_runtime().registry.get_summary()


@v3_foundation_router.get("/datasets")
async def foundation_datasets_list(
    search: str = Query(default=""),
    category: str = Query(default=""),
    status: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    return get_v3_runtime().registry.list_datasets(
        search=search,
        category=category,
        status=status,
        page=page,
        page_size=page_size,
    )


@v3_foundation_router.get("/datasets/{dataset_id}")
async def foundation_dataset_detail(dataset_id: str):
    rec = get_v3_runtime().registry.get_dataset(dataset_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")
    return rec


@v3_foundation_router.get("/jobs")
async def foundation_jobs_list():
    items = get_v3_runtime().list_jobs()
    return {"items": items, "total": len(items)}


@v3_foundation_router.get("/jobs/{job_id}")
async def foundation_job_detail(job_id: str):
    try:
        return get_v3_runtime().get_job(job_id)
    except V3JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc


@v3_foundation_router.post("/datasets/refresh", dependencies=[Depends(_require_operator_token)])
async def foundation_datasets_refresh():
    try:
        return get_v3_runtime().start_dataset_refresh_job()
    except (V3ResourceGuardError, V3JobError, V3FoundationError) as exc:
        raise HTTPException(status_code=exc.http_status, detail={"code": exc.code, "message": exc.message, "detail": exc.detail}) from exc


@v3_foundation_router.post("/datasets/verify", dependencies=[Depends(_require_operator_token)])
async def foundation_datasets_verify(body: VerifyRequestBody = VerifyRequestBody()):
    try:
        return get_v3_runtime().start_bounded_verify_job(max_files=body.max_files)
    except (V3ResourceGuardError, V3JobError, V3FoundationError) as exc:
        raise HTTPException(status_code=exc.http_status, detail={"code": exc.code, "message": exc.message, "detail": exc.detail}) from exc


@v3_foundation_router.post("/jobs/{job_id}/cancel", dependencies=[Depends(_require_operator_token)])
async def foundation_job_cancel(job_id: str):
    try:
        return get_v3_runtime().cancel_job(job_id)
    except V3JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
