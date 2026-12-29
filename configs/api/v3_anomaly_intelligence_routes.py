"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.7 AI Anomaly Intelligence.

Namespace: /api/v3/anomaly-intelligence
- Default shadow posture: SHADOW_RESEARCH_DISABLED.
- Production model promotion is strictly disabled during Phase 9.7.
- All mutations enforce HTTP 401 local operator token.
- Zero arbitrary code, paths, shell commands, or unrestricted model deserialization.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request

_SAFE_JOB_ID_RE = re.compile(r"^[A-Za-z0-9_-]{3,80}$")

from api.security import verify_sensitive_operator_token
from shield_rca.v3.anomaly_intelligence.service import AnomalyIntelligenceV3Service
from shield_rca.v3.network_intelligence.universal_viewer import get_supported_formats

v3_anomaly_intel_router = APIRouter(
    prefix="/api/v3/anomaly-intelligence",
    tags=["V3 AI Anomaly Intelligence"],
)


def _require_operator_token(request: Request) -> str:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    return "authenticated_local_operator"


def _svc() -> AnomalyIntelligenceV3Service:
    root = os.getenv("TRINETRA_RESEARCH_V3_ROOT", "").strip()
    db_ov = os.getenv("TRINETRA_ANOMALY_V3_DB_PATH", "").strip()
    return AnomalyIntelligenceV3Service(
        research_root=Path(root) if root else None,
        db_path=Path(db_ov) if db_ov else None,
    )


@v3_anomaly_intel_router.get("/overview")
async def aii_overview():
    return _svc().get_overview()


@v3_anomaly_intel_router.get("/hardware")
async def aii_hardware():
    return _svc().get_hardware_status()


@v3_anomaly_intel_router.get("/feature-contracts")
async def aii_feature_contracts():
    return {"items": _svc().get_feature_contracts()}


@v3_anomaly_intel_router.get("/neural-catalog")
async def aii_neural_catalog():
    return {"items": _svc().get_neural_catalog()}


@v3_anomaly_intel_router.get("/models")
async def aii_models(limit: int = Query(default=100, ge=1, le=200)):
    return {"items": _svc().repo.list_rows("ai_models", "updated_at", limit=limit)}


@v3_anomaly_intel_router.get("/experiments")
async def aii_experiments(limit: int = Query(default=100, ge=1, le=200)):
    return {"items": _svc().repo.list_rows("ai_experiments", "created_at", limit=limit)}


@v3_anomaly_intel_router.get("/splits")
async def aii_splits(limit: int = Query(default=50, ge=1, le=100)):
    return {"items": _svc().repo.list_rows("ai_splits", "created_at", limit=limit)}


@v3_anomaly_intel_router.get("/drift")
async def aii_drift(limit: int = Query(default=50, ge=1, le=100)):
    return {"items": _svc().repo.list_rows("ai_drift_reports", "created_at", limit=limit)}


@v3_anomaly_intel_router.get("/shadow-events")
async def aii_shadow_events(request: Request, limit: int = Query(default=50, ge=1, le=150)):
    _require_operator_token(request)
    return {"items": _svc().repo.list_rows("ai_shadow_events", "created_at", limit=limit)}


@v3_anomaly_intel_router.get("/advisories")
async def aii_advisories(limit: int = Query(default=50, ge=1, le=100)):
    return {"items": _svc().repo.list_rows("ai_advisories", "created_at", limit=limit)}


@v3_anomaly_intel_router.get("/audit")
async def aii_audit(limit: int = Query(default=50, ge=1, le=150)):
    return {"items": _svc().repo.list_rows("ai_audit_log", "audit_id", limit=limit)}


@v3_anomaly_intel_router.get("/export-formats")
async def aii_export_formats():
    return get_supported_formats()


@v3_anomaly_intel_router.get("/training/jobs")
async def aii_training_jobs(limit: int = Query(default=100, ge=1, le=200)):
    return {"items": _svc().get_training_jobs(limit=limit)}


@v3_anomaly_intel_router.get("/training/jobs/{job_id}")
async def aii_training_job_detail(job_id: str):
    if not _SAFE_JOB_ID_RE.match(job_id):
        raise HTTPException(status_code=400, detail="Invalid job_id format.")
    job = _svc().get_training_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Training job not found.")
    return job


@v3_anomaly_intel_router.post("/training/jobs/{job_id}/cancel")
async def aii_cancel_training_job(job_id: str, request: Request):
    _require_operator_token(request)
    if not _SAFE_JOB_ID_RE.match(job_id):
        raise HTTPException(status_code=400, detail="Invalid job_id format.")
    svc = _svc()
    flag = svc.research_root / "temporary" / f"cancel_{job_id}.flag"
    flag.parent.mkdir(parents=True, exist_ok=True)
    flag.write_text("OPERATOR_CANCELLED", encoding="utf-8")
    svc.repo.record_audit("CANCEL_TRAINING_JOB", "authenticated_local_operator", f"Cancel flag written for {job_id}")
    return {"job_id": job_id, "status": "CANCEL_REQUESTED", "production_model_modified": False}


@v3_anomaly_intel_router.post("/training/request")
async def aii_request_training(request: Request):
    _require_operator_token(request)
    hw = _svc().get_hardware_status()
    if hw["gpu_training_gate"] != "READY_FOR_CUDA_CHECK":
        raise HTTPException(
            status_code=409,
            detail={"status": "BLOCKED_RESOURCE", "blockers": hw["blockers"]},
        )
    return {"status": "QUEUED_RESEARCH_ONLY", "production_promotion_enabled": False}
