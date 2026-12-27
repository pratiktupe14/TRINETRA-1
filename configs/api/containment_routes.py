"""Versioned FastAPI Routes for TRINETRA v2.0 Phase 7.6 Managed Endpoint Containment.

- Physical-host isolation strictly disabled.
- Zero provider credentials transmitted to frontend.
- All mutating endpoints enforce mandatory local operator token auth (`HTTP 401`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v2.containment import (
    ContainmentProposal,
    ManagedEndpoint,
    get_containment_service,
)

containment_router = APIRouter(prefix="/api/v1/containment", tags=["Endpoint Containment v2.0"])


def _require_operator_token(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")


class EnrollEndpointBody(BaseModel):
    endpoint: ManagedEndpoint
    owner_authorized: bool = False


class AssessTrustBody(BaseModel):
    managed_endpoint_id: str
    evidence_refs: list[str] = []
    provider_confirmed_threat: bool = False
    suspicious_activity: bool = False


class SimulateContainmentBody(BaseModel):
    proposal: ContainmentProposal
    expected_plan_hash: str


class AssessRecoveryBody(BaseModel):
    managed_endpoint_id: str
    containment_proposal_id: str
    verified_findings: list[str] = []
    unresolved_findings: list[str] = []


@containment_router.get("/overview")
async def get_overview():
    return get_containment_service().get_overview()


@containment_router.get("/endpoints")
async def list_endpoints(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_containment_service().store.list_endpoints(limit=limit)}


@containment_router.get("/providers")
async def list_providers():
    return {"items": get_containment_service().discover_providers()}


@containment_router.get("/trust")
async def list_trust(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_containment_service().store.list_trust(limit=limit)}


@containment_router.get("/proposals")
async def list_proposals(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_containment_service().store.list_proposals(limit=limit)}


@containment_router.get("/lifecycle")
async def list_lifecycle(limit: int = Query(default=200, ge=1, le=500)):
    return {"items": get_containment_service().store.list_lifecycle_events(limit=limit)}


@containment_router.get("/recovery-assessments")
async def list_recovery_assessments(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_containment_service().store.list_recovery_assessments(limit=limit)}


@containment_router.get("/reintegrations")
async def list_reintegrations(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_containment_service().store.list_reintegrations(limit=limit)}


@containment_router.get("/audit")
async def list_audit(limit: int = Query(default=200, ge=1, le=500)):
    return {"items": get_containment_service().store.list_audit(limit=limit)}


@containment_router.post("/providers/discover", dependencies=[Depends(_require_operator_token)])
async def force_discover():
    return {"items": get_containment_service().discover_providers(force=True)}


@containment_router.post("/endpoints/enroll", dependencies=[Depends(_require_operator_token)])
async def enroll_endpoint(body: EnrollEndpointBody):
    try:
        return get_containment_service().enroll_endpoint(body.endpoint, owner_authorized=body.owner_authorized)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@containment_router.post("/endpoints/{ep_id}/revoke", dependencies=[Depends(_require_operator_token)])
async def revoke_endpoint(ep_id: str):
    try:
        return get_containment_service().revoke_endpoint(ep_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@containment_router.post("/trust/assess", dependencies=[Depends(_require_operator_token)])
async def assess_trust(body: AssessTrustBody):
    try:
        return get_containment_service().assess_trust(
            body.managed_endpoint_id,
            body.evidence_refs,
            provider_confirmed_threat=body.provider_confirmed_threat,
            suspicious_activity=body.suspicious_activity,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@containment_router.post("/proposals", dependencies=[Depends(_require_operator_token)])
async def propose_containment(proposal: ContainmentProposal):
    return get_containment_service().propose_containment(proposal)


@containment_router.post("/simulate", dependencies=[Depends(_require_operator_token)])
async def simulate_containment(body: SimulateContainmentBody):
    return get_containment_service().execute_simulated_containment(
        body.proposal,
        expected_plan_hash=body.expected_plan_hash,
    )


@containment_router.post("/recovery/assess", dependencies=[Depends(_require_operator_token)])
async def assess_recovery(body: AssessRecoveryBody):
    return get_containment_service().assess_recovery(
        body.managed_endpoint_id,
        body.containment_proposal_id,
        verified_findings=body.verified_findings,
        unresolved_findings=body.unresolved_findings,
    )
