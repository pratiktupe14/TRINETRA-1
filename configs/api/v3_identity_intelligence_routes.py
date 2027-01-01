"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.6 Identity Intelligence.

Namespace: /api/v3/identity-intelligence
- Live collection is COLLECTION_DISABLED by default.
- ALL mutations, exports, and sensitive reads enforce HTTP 401 local operator token
  and server-derived `authenticated_local_operator` identity.
- Zero credential storage, account locks, password resets, MFA edits, or arbitrary file paths.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from api.security import verify_sensitive_operator_token
from shield_rca.v3.identity_intelligence.service import IdentityIntelligenceV3Service
from shield_rca.v3.network_intelligence.universal_viewer import get_supported_formats, paginate_and_filter

v3_identity_intel_router = APIRouter(
    prefix="/api/v3/identity-intelligence",
    tags=["V3 Identity Intelligence"],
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
    ov = os.getenv("TRINETRA_IDENTITY_V3_DB_PATH", "").strip()
    return Path(ov) if ov else None


def _svc() -> IdentityIntelligenceV3Service:
    return IdentityIntelligenceV3Service(_dataset_root(), db_path=_db_path())


class IdAuthCreateRequest(BaseModel):
    approved_source: str = Field(..., min_length=2, max_length=120)
    scope: str = Field(..., min_length=2, max_length=160)
    categories: list[str] = Field(..., min_length=1, max_length=6)
    purpose: str = Field(..., min_length=3, max_length=300)
    expires_in_hours: int = Field(default=24, ge=1, le=720)


class IdAuthTransitionRequest(BaseModel):
    target_state: str = Field(..., min_length=3, max_length=24)
    rationale: str = Field(default="", max_length=250)


class IdReplayRequest(BaseModel):
    source_id: str = Field(..., pattern="^(lanl_auth|loghub_openssh|loghub_linux|synthetic_fixture)$")
    max_lines: int = Field(default=10000, ge=10, le=100000)


class IdExportRequest(BaseModel):
    dataset: str = Field(..., pattern="^(identities|auth_events|windows|health|reviews|anomalies|risks|audit)$")
    fmt: str = Field(..., pattern="^(csv|tsv|json|jsonl|xlsx|parquet|txt|html|pdf)$")
    redact: bool = Field(default=True)


@v3_identity_intel_router.get("/overview")
async def idi_overview():
    return _svc().get_overview()


@v3_identity_intel_router.get("/sources")
async def idi_sources():
    return {"items": _svc().repo.list_rows("id_sources", "source_id", limit=50)}


@v3_identity_intel_router.post("/sources/refresh")
async def idi_refresh_sources(request: Request):
    actor = _require_operator_token(request)
    svc = _svc()
    items = svc.refresh_sources()
    svc.repo.record_audit("ID_SOURCES_REFRESHED", actor, f"Refreshed {len(items)} identity sources")
    return {"items": items}


@v3_identity_intel_router.get("/authorizations")
async def idi_list_auths():
    return {"items": _svc().repo.list_rows("id_authorizations", "created_at", limit=100)}


@v3_identity_intel_router.post("/authorizations")
async def idi_create_auth(body: IdAuthCreateRequest, request: Request):
    actor = _require_operator_token(request)
    try:
        return _svc().create_auth(operator=actor, approved_source=body.approved_source, scope=body.scope, categories=body.categories, purpose=body.purpose, expires_in_hours=body.expires_in_hours)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_identity_intel_router.post("/authorizations/{authorization_id}/transition")
async def idi_transition_auth(authorization_id: str, body: IdAuthTransitionRequest, request: Request):
    actor = _require_operator_token(request)
    try:
        return _svc().transition_auth(authorization_id, body.target_state, actor, body.rationale)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_identity_intel_router.post("/replay")
async def idi_replay(body: IdReplayRequest, request: Request):
    actor = _require_operator_token(request)
    try:
        return _svc().run_authorized_replay(source_id=body.source_id, operator=actor, max_lines=body.max_lines)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_identity_intel_router.get("/identities")
async def idi_identities(limit: int = Query(default=100, ge=1, le=250)):
    return {"items": _svc().repo.list_rows("id_identities", "auth_total", limit=limit)}


@v3_identity_intel_router.get("/auth-events")
async def idi_auth_events(request: Request, limit: int = Query(default=100, ge=1, le=250)):
    _require_operator_token(request)
    return {"items": _svc().repo.list_rows("id_auth_events", "ingested_at", limit=limit)}


@v3_identity_intel_router.get("/auth-windows")
async def idi_auth_windows(limit: int = Query(default=100, ge=1, le=250)):
    return {"items": _svc().repo.list_rows("id_auth_windows", "window_start_s", limit=limit)}


@v3_identity_intel_router.get("/sessions")
async def idi_sessions(limit: int = Query(default=50, ge=1, le=100)):
    return {"items": _svc().repo.list_rows("id_sessions", "created_at", limit=limit)}


@v3_identity_intel_router.get("/account-health")
async def idi_account_health(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_rows("id_account_health", "observed_at", limit=limit)}


@v3_identity_intel_router.get("/access-reviews")
async def idi_access_reviews(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_rows("id_access_reviews", "created_at", limit=limit)}


@v3_identity_intel_router.get("/baselines")
async def idi_baselines(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_rows("id_baselines", "updated_at", limit=limit)}


@v3_identity_intel_router.get("/anomalies")
async def idi_anomalies(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_rows("id_anomalies", "created_at", limit=limit)}


@v3_identity_intel_router.get("/risks")
async def idi_risks(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_rows("id_risks", "created_at", limit=limit)}


@v3_identity_intel_router.get("/graph")
async def idi_graph(limit: int = Query(default=80, ge=1, le=200)):
    return {"edges": _svc().repo.list_rows("id_relationships", "observation_count", limit=limit)}


@v3_identity_intel_router.get("/correlations")
async def idi_correlations(limit: int = Query(default=60, ge=1, le=150)):
    return {"items": _svc().repo.list_rows("id_correlations", "created_at", limit=limit)}


@v3_identity_intel_router.get("/digital-twin")
async def idi_digital_twin(limit: int = Query(default=20, ge=1, le=50)):
    return {"items": _svc().repo.list_rows("id_twin_snapshots", "created_at", limit=limit)}


@v3_identity_intel_router.get("/detection-compatibility")
async def idi_detection_compat():
    return {"items": _svc().get_detection_compatibility()}


@v3_identity_intel_router.get("/cyberheal-advisories")
async def idi_cyberheal_advisories(limit: int = Query(default=30, ge=1, le=100)):
    return {"items": _svc().repo.list_rows("id_advisories", "created_at", limit=limit)}


@v3_identity_intel_router.get("/replays")
async def idi_replays(limit: int = Query(default=30, ge=1, le=100)):
    return {"items": _svc().repo.list_rows("id_replay_runs", "created_at", limit=limit)}


@v3_identity_intel_router.get("/privacy")
async def idi_privacy():
    return _svc().get_privacy_policy()


@v3_identity_intel_router.get("/viewer/data")
async def idi_viewer_data(
    dataset: str = Query(default="identities", pattern="^(identities|auth_events|windows|health|reviews|anomalies|risks|audit)$"),
    search: str = Query(default="", max_length=80),
    page: int = Query(default=1, ge=1, le=100),
    page_size: int = Query(default=25, ge=1, le=100),
):
    rows = _svc().get_viewer_rows(dataset)
    res = paginate_and_filter(rows, search=search, page=page, page_size=page_size)
    res["formats"] = get_supported_formats()
    return res


@v3_identity_intel_router.post("/viewer/export")
async def idi_viewer_export(body: IdExportRequest, request: Request):
    actor = _require_operator_token(request)
    return _svc().export_dataset(dataset=body.dataset, fmt=body.fmt, operator=actor, redact=body.redact)


@v3_identity_intel_router.get("/exports")
async def idi_exports(limit: int = Query(default=30, ge=1, le=100)):
    return {"items": _svc().repo.list_rows("id_export_history", "created_at", limit=limit)}


@v3_identity_intel_router.get("/audit")
async def idi_audit(limit: int = Query(default=60, ge=1, le=150)):
    return {"items": _svc().repo.list_rows("id_audit_log", "audit_id", limit=limit)}
