"""Versioned FastAPI Routes for TRINETRA v2.0 Phase 7.5 OS Intelligence & System Recovery.

- Read-only Windows OS health & diagnostic capability discovery.
- Physical-host OS repair, service mutations, and arbitrary commands strictly disabled.
- All mutating endpoints enforce mandatory local operator token auth (`HTTP 401`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v2.system_recovery import (
    AuthorizedApplication,
    RecoveryProposal,
    get_system_recovery_service,
)

system_recovery_router = APIRouter(prefix="/api/v1/system-recovery", tags=["System Recovery v2.0"])


def _require_operator_token(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")


class RegisterAppBody(BaseModel):
    app: AuthorizedApplication
    authorized: bool = False


class RcaBody(BaseModel):
    incident_id: str
    target_id: str
    symptoms: list[str]
    evidence_refs: list[str] = []
    failure_hint: str = "UNKNOWN"


class SimulateRecoveryBody(BaseModel):
    proposal: RecoveryProposal
    expected_plan_hash: str


class DependencyCheckBody(BaseModel):
    declared: list[str]


@system_recovery_router.get("/overview")
async def get_overview():
    return get_system_recovery_service().get_overview()


@system_recovery_router.get("/observations")
async def list_observations(limit: int = Query(default=50, ge=1, le=200)):
    return {"items": get_system_recovery_service().store.list_observations(limit=limit)}


@system_recovery_router.get("/providers")
async def list_providers():
    return {"items": get_system_recovery_service().discover_providers()}


@system_recovery_router.get("/os-adapters")
async def list_os_adapters():
    return {"items": get_system_recovery_service().os_adapters.list_adapters()}


@system_recovery_router.get("/applications")
async def list_applications(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_system_recovery_service().store.list_applications(limit=limit)}


@system_recovery_router.get("/service-findings")
async def list_service_findings(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_system_recovery_service().store.list_service_findings(limit=limit)}


@system_recovery_router.get("/config-baselines")
async def list_config_baselines(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_system_recovery_service().store.list_config_baselines(limit=limit)}


@system_recovery_router.get("/diagnoses")
async def list_diagnoses(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_system_recovery_service().store.list_diagnoses(limit=limit)}


@system_recovery_router.get("/proposals")
async def list_proposals(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_system_recovery_service().store.list_proposals(limit=limit)}


@system_recovery_router.get("/executions")
async def list_executions(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_system_recovery_service().store.list_executions(limit=limit)}


@system_recovery_router.get("/audit")
async def list_audit(limit: int = Query(default=200, ge=1, le=500)):
    return {"items": get_system_recovery_service().store.list_audit(limit=limit)}


@system_recovery_router.post("/collect", dependencies=[Depends(_require_operator_token)])
async def collect_health():
    return get_system_recovery_service().collect_health()


@system_recovery_router.post("/providers/discover", dependencies=[Depends(_require_operator_token)])
async def force_discover():
    return {"items": get_system_recovery_service().discover_providers(force=True)}


@system_recovery_router.post("/applications/register", dependencies=[Depends(_require_operator_token)])
async def register_app(body: RegisterAppBody):
    try:
        return get_system_recovery_service().register_application(body.app, authorized=body.authorized)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@system_recovery_router.post("/rca", dependencies=[Depends(_require_operator_token)])
async def run_rca(body: RcaBody):
    return get_system_recovery_service().run_rca(
        body.incident_id,
        body.target_id,
        body.symptoms,
        body.evidence_refs,
        failure_hint=body.failure_hint,
    )


@system_recovery_router.post("/dependencies/check", dependencies=[Depends(_require_operator_token)])
async def check_dependencies(body: DependencyCheckBody):
    return get_system_recovery_service().check_dependencies(body.declared)


@system_recovery_router.post("/proposals", dependencies=[Depends(_require_operator_token)])
async def propose_recovery(proposal: RecoveryProposal):
    return get_system_recovery_service().propose_recovery(proposal)


@system_recovery_router.post("/simulate", dependencies=[Depends(_require_operator_token)])
async def simulate_recovery(body: SimulateRecoveryBody):
    return get_system_recovery_service().simulate_recovery_execution(
        body.proposal,
        expected_plan_hash=body.expected_plan_hash,
    )
