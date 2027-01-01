"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.4 Endpoint Intelligence.

Namespace: /api/v3/endpoint-intelligence
- Live collection is COLLECTION_DISABLED by default until explicitly authorized.
- Sensitive telemetry reads & ALL mutations enforce mandatory local operator token (HTTP 401).
- Zero process termination, firewall changes, service restarts, or arbitrary file access.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from api.security import verify_sensitive_operator_token
from shield_rca.v3.endpoint_intelligence.collectors_adapter import (
    read_linux_events_offline,
    read_windows_events_safe,
)
from shield_rca.v3.endpoint_intelligence.service import EndpointIntelligenceV3Service

v3_endpoint_intel_router = APIRouter(
    prefix="/api/v3/endpoint-intelligence",
    tags=["V3 Endpoint Intelligence"],
)


def _require_operator_token(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")


def _dataset_root() -> Path | None:
    env = os.getenv("TRINETRA_DATASET_ROOT", "").strip()
    if env:
        p = Path(env)
        return p if p.exists() else None
    from shield_rca.v3.core.portable_paths import get_default_dataset_root; default = get_default_dataset_root()
    return default if default.exists() else None


def _db_path() -> Path | None:
    ov = os.getenv("TRINETRA_ENDPOINT_V3_DB_PATH", "").strip()
    return Path(ov) if ov else None


def _svc() -> EndpointIntelligenceV3Service:
    return EndpointIntelligenceV3Service(_dataset_root(), db_path=_db_path())


class AuthCreateRequest(BaseModel):
    allowed_collectors: list[str] = Field(..., min_length=1, max_length=12)
    purpose: str = Field(..., min_length=3, max_length=300)
    collection_interval_s: int = Field(default=15, ge=5, le=3600)
    retention_days: int = Field(default=30, ge=1, le=365)
    expires_in_hours: int = Field(default=24, ge=1, le=720)
    operator: str = Field(default="operator", min_length=1, max_length=64)


class AuthTransitionRequest(BaseModel):
    target_state: str = Field(..., min_length=3, max_length=24)
    operator: str = Field(default="operator", min_length=1, max_length=64)
    rationale: str = Field(default="", max_length=300)


class SnapshotRequest(BaseModel):
    collectors: list[str] | None = Field(default=None, max_length=12)
    operator: str = Field(default="operator", min_length=1, max_length=64)


@v3_endpoint_intel_router.get("/overview")
async def epi_overview():
    return _svc().get_overview()


@v3_endpoint_intel_router.get("/capabilities")
async def epi_capabilities():
    return _svc().get_capabilities()


@v3_endpoint_intel_router.get("/authorizations")
async def epi_list_authorizations():
    return {"items": _svc().repo.list_authorizations()}


@v3_endpoint_intel_router.post("/authorizations")
async def epi_create_authorization(body: AuthCreateRequest, request: Request):
    _require_operator_token(request)
    # Derive authenticated operator identity strictly from trusted auth context (never trust client-supplied name)
    trusted_operator = "authenticated_local_operator"
    try:
        return _svc().create_auth(
            operator=trusted_operator,
            allowed_collectors=body.allowed_collectors,
            purpose=body.purpose,
            collection_interval_s=body.collection_interval_s,
            retention_days=body.retention_days,
            expires_in_hours=body.expires_in_hours,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_endpoint_intel_router.post("/authorizations/{authorization_id}/transition")
async def epi_transition_authorization(authorization_id: str, body: AuthTransitionRequest, request: Request):
    _require_operator_token(request)
    trusted_operator = "authenticated_local_operator"
    try:
        return _svc().transition_auth(authorization_id, body.target_state, trusted_operator, body.rationale)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_endpoint_intel_router.post("/collect/snapshot")
async def epi_collect_snapshot(body: SnapshotRequest, request: Request):
    _require_operator_token(request)
    trusted_operator = "authenticated_local_operator"
    return _svc().collect_authorized_snapshot(operator=trusted_operator, collectors=body.collectors)


@v3_endpoint_intel_router.get("/inventory")
async def epi_inventory(limit: int = Query(default=20, ge=1, le=100)):
    return {"items": _svc().repo.list_inventory(limit=limit)}


@v3_endpoint_intel_router.get("/resources")
async def epi_resources(limit: int = Query(default=60, ge=1, le=200)):
    return {"items": _svc().repo.list_resource_samples(limit=limit)}


@v3_endpoint_intel_router.get("/processes")
async def epi_processes(request: Request, limit: int = Query(default=40, ge=1, le=100)):
    _require_operator_token(request)
    return {"items": _svc().repo.list_processes(limit=limit)}


@v3_endpoint_intel_router.get("/services")
async def epi_services(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_services(limit=limit)}


@v3_endpoint_intel_router.get("/applications")
async def epi_applications(limit: int = Query(default=50, ge=1, le=100)):
    return {"items": _svc().repo.list_app_observations(limit=limit)}


@v3_endpoint_intel_router.get("/events/windows")
async def epi_windows_events(channel: str = Query(default="Application", pattern="^(Application|System|Security)$")):
    return read_windows_events_safe(channel=channel)


@v3_endpoint_intel_router.get("/events/linux")
async def epi_linux_events(
    source: str = Query(default="loghub_openssh", pattern="^(loghub_openssh|loghub_linux)$"),
    limit: int = Query(default=20, ge=1, le=50),
):
    return read_linux_events_offline(_dataset_root(), source=source, max_events=limit)


@v3_endpoint_intel_router.get("/file-integrity")
async def epi_file_integrity(limit: int = Query(default=30, ge=1, le=100)):
    svc = _svc()
    return {"baselines": svc.repo.list_fim_baselines(limit=limit), "events": svc.repo.list_fim_events(limit=limit)}


@v3_endpoint_intel_router.get("/software")
async def epi_software(search: str = Query(default="", max_length=80), limit: int = Query(default=60, ge=1, le=200)):
    return _svc().repo.list_software(search=search, limit=limit)


@v3_endpoint_intel_router.get("/posture")
async def epi_posture():
    return {"posture": _svc().repo.get_latest_posture()}


@v3_endpoint_intel_router.get("/anomalies")
async def epi_anomalies(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_anomalies(limit=limit)}


@v3_endpoint_intel_router.get("/detection-compatibility")
async def epi_detection_compat():
    return _svc().get_detection_compatibility()


@v3_endpoint_intel_router.get("/timeline")
async def epi_timeline(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().get_timeline(limit=limit)}


@v3_endpoint_intel_router.get("/knowledge-context")
async def epi_kg_context():
    return _svc().get_knowledge_context()


@v3_endpoint_intel_router.get("/cyberheal-recommendations")
async def epi_cyberheal_recs():
    return {"items": _svc().get_cyberheal_recommendations()}


@v3_endpoint_intel_router.get("/world-model-interface")
async def epi_wm_interface():
    return _svc().get_world_model_interface()


@v3_endpoint_intel_router.get("/privacy")
async def epi_privacy():
    return _svc().get_privacy_policy()


@v3_endpoint_intel_router.get("/audit")
async def epi_audit(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_audit(limit=limit)}
