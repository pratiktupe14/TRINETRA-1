"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.9B/9.9C Predictive World Model Research.

Namespace: /api/v3/predictive-world-model
- Read-only research API; zero neural training, zero model promotion, zero arbitrary paths/SQL.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request

from api.security import verify_sensitive_operator_token
from shield_rca.v3.network_intelligence.universal_viewer import get_supported_formats
from shield_rca.v3.predictive_world_model.service import PredictiveWorldModelService

v3_pwm_router = APIRouter(
    prefix="/api/v3/predictive-world-model",
    tags=["V3 Predictive World Model Research"],
)


def _svc() -> PredictiveWorldModelService:
    ov = os.getenv("TRINETRA_PWM_V3_ROOT", "").strip()
    return PredictiveWorldModelService(research_root=Path(ov) if ov else None)


@v3_pwm_router.get("/overview")
async def pwm_overview():
    return _svc().get_overview()


@v3_pwm_router.get("/datasets")
async def pwm_datasets():
    return {"items": _svc().get_datasets()}


@v3_pwm_router.get("/feature-contract")
async def pwm_feature_contract(limit: int = Query(default=280, ge=1, le=280)):
    return {"items": _svc().get_feature_contract()[:limit]}


@v3_pwm_router.get("/feature-quality")
async def pwm_feature_quality():
    q = _svc().get_feature_quality()
    return {"items": [{"dataset_id": k, **v} for k, v in q.items()]}


@v3_pwm_router.get("/splits")
async def pwm_splits():
    return _svc().get_splits()


@v3_pwm_router.get("/leakage")
async def pwm_leakage():
    return _svc().get_leakage()


@v3_pwm_router.get("/horizon-metrics")
async def pwm_horizon_metrics(horizon: int | None = Query(default=None)):
    items = _svc().get_horizon_metrics()
    if horizon is not None:
        items = [x for x in items if x.get("horizon") == horizon]
    return {"items": items}


@v3_pwm_router.get("/feature-errors")
async def pwm_feature_errors():
    return {"items": _svc().get_feature_errors()}


@v3_pwm_router.get("/external-generalization")
async def pwm_external_gen():
    return _svc().get_external_gen()


@v3_pwm_router.get("/neural-readiness")
async def pwm_neural_readiness():
    return {"items": _svc().get_neural_readiness()}


@v3_pwm_router.get("/export-formats")
async def pwm_export_formats():
    return get_supported_formats()


@v3_pwm_router.post("/training/lock")
async def pwm_training_lock(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(status_code=409, detail={"status": "PHASE_9_9D_NOT_STARTED", "gpu_training_activated": False})
