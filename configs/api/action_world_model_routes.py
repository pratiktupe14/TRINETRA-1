"""Versioned FastAPI Routes for TRINETRA v2.0 Phase 7.8 Action-Conditioned World Model.

- Strictly research-only & advisory; zero autonomous host execution.
- All mutating endpoints enforce mandatory local operator token auth (`HTTP 401`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v2.action_world_model import (
    SCENARIO_PAIRED_ACTIONS,
    SUPPORTED_FIXTURE_ACTIONS,
    CyberDigitalTwinState,
    DefensiveActionType,
    export_experience_schema,
    export_twin_schema,
    get_action_world_model_service,
)

action_world_model_router = APIRouter(prefix="/api/v1/action-world-model", tags=["Action World Model v2.0"])


def _require_operator_token(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")


class CompareActionsBody(BaseModel):
    state: CyberDigitalTwinState
    actions: list[DefensiveActionType] = []


class RunLabBody(BaseModel):
    n_seeds: int = 8


@action_world_model_router.get("/overview")
async def get_overview():
    return get_action_world_model_service().get_overview()


@action_world_model_router.get("/twin/schema")
async def get_twin_schema():
    return export_twin_schema()


@action_world_model_router.get("/experience/schema")
async def get_experience_schema():
    return export_experience_schema()


@action_world_model_router.get("/twins")
async def list_twins(limit: int = Query(default=50, ge=1, le=200)):
    return {"items": get_action_world_model_service().store.list_twins(limit=limit)}


@action_world_model_router.get("/actions")
async def list_actions():
    return {
        "all_actions": [a.value for a in DefensiveActionType],
        "supported_fixture_actions": sorted(a.value for a in SUPPORTED_FIXTURE_ACTIONS),
        "host_execution_enabled": False,
    }


@action_world_model_router.get("/scenarios")
async def list_scenarios():
    return {
        "items": [
            {"scenario_id": k, "control": v[0].value, "intervention": v[1].value}
            for k, v in SCENARIO_PAIRED_ACTIONS.items()
        ]
    }


@action_world_model_router.get("/experiences")
async def list_experiences(limit: int = Query(default=200, ge=1, le=1000)):
    return {"items": get_action_world_model_service().store.list_experiences(limit=limit)}


@action_world_model_router.get("/evaluations")
async def list_evaluations(limit: int = Query(default=50, ge=1, le=200)):
    return {"items": get_action_world_model_service().store.list_evaluations(limit=limit)}


@action_world_model_router.post("/lab/run", dependencies=[Depends(_require_operator_token)])
async def run_lab(body: RunLabBody):
    return get_action_world_model_service().run_lab_and_evaluate(n_seeds=max(2, min(body.n_seeds, 32)))


@action_world_model_router.post("/compare", dependencies=[Depends(_require_operator_token)])
async def compare_actions(body: CompareActionsBody):
    return {"comparisons": get_action_world_model_service().compare_actions(body.state, body.actions)}
