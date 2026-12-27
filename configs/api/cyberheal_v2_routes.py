"""Versioned FastAPI Routes for TRINETRA v2.0 Phase 7.9 Unified CyberHeal v2 Orchestration.

- Level 4 production autonomous defence strictly DESIGN_ONLY_DISABLED.
- All mutating endpoints enforce mandatory local operator token auth (`HTTP 401`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v2.cyberheal_v2 import (
    INTEGRATED_SCENARIOS_A_TO_N,
    AutonomyLevel,
    UnifiedIncidentEnvelope,
    export_response_plan_schema,
    export_unified_incident_schema,
    get_cyberheal_v2_orchestrator,
    get_defensive_capability_registry,
)

cyberheal_v2_router = APIRouter(prefix="/api/v1/cyberheal-v2", tags=["CyberHeal v2 Orchestration"])


def _require_operator_token(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")


class EmergencyStopBody(BaseModel):
    active: bool
    reason: str = "operator"


class RunWorkflowBody(BaseModel):
    scenario_id: str
    idempotency_key: str
    target_authorized: bool = True
    approval_valid: bool = True
    ood_or_low_conf: bool = False
    inject_verify_fail: bool = False
    autonomy_level: AutonomyLevel = AutonomyLevel.LEVEL_2_HUMAN_APPROVED_FIXTURE


@cyberheal_v2_router.get("/overview")
async def get_overview():
    return get_cyberheal_v2_orchestrator().get_overview()


@cyberheal_v2_router.get("/capabilities")
async def get_capabilities():
    return {"items": get_defensive_capability_registry()}


@cyberheal_v2_router.get("/scenarios")
async def get_scenarios():
    return {"items": INTEGRATED_SCENARIOS_A_TO_N}


@cyberheal_v2_router.get("/incident-schema")
async def get_inc_schema():
    return export_unified_incident_schema()


@cyberheal_v2_router.get("/plan-schema")
async def get_plan_schema():
    return export_response_plan_schema()


@cyberheal_v2_router.get("/incidents")
async def list_incidents(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_cyberheal_v2_orchestrator().store.list_incidents(limit=limit)}


@cyberheal_v2_router.get("/workflows")
async def list_workflows(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_cyberheal_v2_orchestrator().store.list_workflows(limit=limit)}


@cyberheal_v2_router.get("/learning")
async def list_learning(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_cyberheal_v2_orchestrator().store.list_learning(limit=limit)}


@cyberheal_v2_router.get("/audit")
async def list_audit(limit: int = Query(default=200, ge=1, le=500)):
    return {"items": get_cyberheal_v2_orchestrator().store.list_audit(limit=limit)}


@cyberheal_v2_router.post("/emergency-stop", dependencies=[Depends(_require_operator_token)])
async def set_emergency_stop(body: EmergencyStopBody):
    return get_cyberheal_v2_orchestrator().set_emergency_stop(body.active, body.reason)


@cyberheal_v2_router.post("/workflows/run", dependencies=[Depends(_require_operator_token)])
async def run_workflow(body: RunWorkflowBody):
    return get_cyberheal_v2_orchestrator().run_workflow(
        scenario_id=body.scenario_id,
        idempotency_key=body.idempotency_key,
        target_authorized=body.target_authorized,
        approval_valid=body.approval_valid,
        ood_or_low_conf=body.ood_or_low_conf,
        inject_verify_fail=body.inject_verify_fail,
        autonomy_level=body.autonomy_level,
    )


@cyberheal_v2_router.post("/incidents", dependencies=[Depends(_require_operator_token)])
async def create_unified_incident(inc: UnifiedIncidentEnvelope):
    d = inc.model_dump()
    get_cyberheal_v2_orchestrator().store.save_incident(d)
    return d
