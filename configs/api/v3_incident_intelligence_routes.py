"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.8 Unified Incident Intelligence.

Namespace: /api/v3/incident-intelligence
- Strictly advisory: guardian_required=True, remediation_authorized=False.
- HTTP 401 local operator token enforced on sensitive reads, mutations & exports.
- Server-derived operator identity; zero arbitrary SQL, shell, or filesystem paths.
- Zero mutation of legacy cyberheal.db.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api.security import verify_sensitive_operator_token
from shield_rca.v3.incident_intelligence.evidence_contracts import utc_now_iso
from shield_rca.v3.incident_intelligence.privacy import is_safe_id
from shield_rca.v3.incident_intelligence.service import IncidentIntelligenceV3Service
from shield_rca.v3.network_intelligence.universal_viewer import get_supported_formats

v3_incident_intel_router = APIRouter(
    prefix="/api/v3/incident-intelligence",
    tags=["V3 Unified Incident Intelligence"],
)


def _require_operator(request: Request) -> str:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    return "authenticated_local_operator"


def _svc() -> IncidentIntelligenceV3Service:
    ov = os.getenv("TRINETRA_INCIDENT_V3_DB_PATH", "").strip()
    return IncidentIntelligenceV3Service(db_path=Path(ov) if ov else None)


class ReplayBatchRequest(BaseModel):
    namespace: str = Field(default="controlled_fixture", min_length=2, max_length=60)
    window_key: str = Field(default="5m")
    events: list[dict[str, Any]] = Field(default_factory=list, max_length=500)


class TransitionRequest(BaseModel):
    target_state: str = Field(min_length=2, max_length=40)
    rationale: str = Field(default="", max_length=400)


class ReflectiveLearningRequest(BaseModel):
    incident_id: str = Field(min_length=3, max_length=80)
    outcome: str = Field(min_length=3, max_length=60)
    notes: str = Field(default="", max_length=500)


@v3_incident_intel_router.get("/overview")
async def inci_overview():
    return _svc().get_overview()


@v3_incident_intel_router.get("/capabilities")
async def inci_capabilities():
    return _svc().get_capabilities()


@v3_incident_intel_router.get("/sources")
async def inci_sources():
    return {"items": _svc().get_capabilities()["bridges"]}


@v3_incident_intel_router.get("/cyberheal-roles")
async def inci_cyberheal_roles():
    return {"items": _svc().get_capabilities()["cyberheal_roles"]}


@v3_incident_intel_router.get("/evidence")
async def inci_evidence(request: Request, limit: int = Query(default=100, ge=1, le=200), offset: int = Query(default=0, ge=0)):
    _require_operator(request)
    return {"items": _svc().repo.list_table("ii_evidence", "ingested_at_utc", limit=limit, offset=offset)}


@v3_incident_intel_router.get("/dedup-log")
async def inci_dedup_log(limit: int = Query(default=100, ge=1, le=200)):
    return {"items": _svc().repo.list_table("ii_dedup_log", "log_id", limit=limit)}


@v3_incident_intel_router.get("/entity-associations")
async def inci_entity_associations(limit: int = Query(default=100, ge=1, le=200)):
    return {"items": _svc().repo.list_table("ii_entity_associations", "created_at", limit=limit)}


@v3_incident_intel_router.get("/correlations")
async def inci_correlations(limit: int = Query(default=100, ge=1, le=200)):
    return {"items": _svc().repo.list_table("ii_correlations", "created_at", limit=limit)}


@v3_incident_intel_router.get("/incidents")
async def inci_incidents(limit: int = Query(default=100, ge=1, le=200), offset: int = Query(default=0, ge=0)):
    return {"items": _svc().repo.list_table("ii_incidents", "updated_at", limit=limit, offset=offset)}


@v3_incident_intel_router.get("/incidents/{incident_id}")
async def inci_incident_detail(incident_id: str, request: Request):
    _require_operator(request)
    if not is_safe_id(incident_id):
        raise HTTPException(status_code=400, detail="Invalid incident_id format.")
    bundle = _svc().get_incident_bundle(incident_id)
    if bundle is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return bundle


@v3_incident_intel_router.post("/incidents/{incident_id}/transition")
async def inci_transition(incident_id: str, body: TransitionRequest, request: Request):
    actor = _require_operator(request)
    if not is_safe_id(incident_id):
        raise HTTPException(status_code=400, detail="Invalid incident_id format.")
    try:
        return _svc().transition_incident(incident_id, body.target_state, operator_id=actor, rationale=body.rationale)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_incident_intel_router.get("/hypotheses")
async def inci_hypotheses(limit: int = Query(default=100, ge=1, le=200)):
    return {"items": _svc().repo.list_table("ii_hypotheses", "created_at", limit=limit)}


@v3_incident_intel_router.get("/response-plans")
async def inci_response_plans(limit: int = Query(default=100, ge=1, le=200)):
    return {"items": _svc().repo.list_table("ii_response_plans", "created_at", limit=limit)}


@v3_incident_intel_router.get("/digital-twin")
async def inci_digital_twin(limit: int = Query(default=50, ge=1, le=100)):
    return {"items": _svc().repo.list_table("ii_twin_snapshots", "created_at", limit=limit)}


@v3_incident_intel_router.get("/replays")
async def inci_replays(limit: int = Query(default=50, ge=1, le=100)):
    return {"items": _svc().repo.list_table("ii_replay_runs", "created_at", limit=limit)}


@v3_incident_intel_router.post("/replay/ingest")
async def inci_replay_ingest(body: ReplayBatchRequest, request: Request):
    actor = _require_operator(request)
    if not body.events:
        raise HTTPException(status_code=400, detail="events list must be non-empty.")
    try:
        return _svc().ingest_replay_batch(body.events, namespace=body.namespace, window_key=body.window_key, actor=actor)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_incident_intel_router.get("/reflective-learning")
async def inci_rl_list(limit: int = Query(default=50, ge=1, le=100)):
    return {"items": _svc().repo.list_table("ii_reflective_learning", "created_at", limit=limit)}


@v3_incident_intel_router.post("/reflective-learning")
async def inci_rl_create(body: ReflectiveLearningRequest, request: Request):
    actor = _require_operator(request)
    if not is_safe_id(body.incident_id):
        raise HTTPException(status_code=400, detail="Invalid incident_id.")
    svc = _svc()
    lid = f"rl_{body.incident_id[-8:]}_{utc_now_iso().replace(':','').replace('-','')}"
    svc.repo.save_generic(
        "ii_reflective_learning",
        ("learning_id", "incident_id", "outcome", "auto_retrain_enabled", "details_json", "created_at"),
        [(lid, body.incident_id, body.outcome, 0, json.dumps({"notes": body.notes, "actor": actor}), utc_now_iso())],
    )
    svc.repo.record_audit("REFLECTIVE_LEARNING_RECORDED", actor, f"{lid} for {body.incident_id}: {body.outcome}")
    return {"learning_id": lid, "auto_retrain_enabled": False}


@v3_incident_intel_router.get("/audit")
async def inci_audit(request: Request, limit: int = Query(default=100, ge=1, le=200)):
    _require_operator(request)
    return {"items": _svc().repo.list_table("ii_audit_log", "audit_id", limit=limit)}


@v3_incident_intel_router.get("/export-formats")
async def inci_export_formats():
    return get_supported_formats()


@v3_incident_intel_router.get("/export/{fmt}")
async def inci_export(fmt: str, request: Request, redacted: bool = Query(default=True)):
    actor = _require_operator(request)
    if fmt.lower() not in {"json", "jsonl", "csv", "tsv", "txt", "html", "pdf"}:
        raise HTTPException(status_code=400, detail="Unsupported export format.")
    blob, media_type, filename = _svc().export_incidents(fmt, actor=actor, redacted=redacted)
    return Response(content=blob, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{filename}"'})
