"""Versioned FastAPI Routes for TRINETRA v2.0 Phase 7.3 Firewall Management.

- Read-only Windows Firewall profile & rule discovery (cached).
- Physical-host firewall writes strictly blocked (`SAFE_MODE=True`).
- All mutating endpoints enforce mandatory local operator token auth (`HTTP 401`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v2.firewall import FirewallRecommendation, get_firewall_service

firewall_router = APIRouter(prefix="/api/v1/firewall", tags=["Firewall Management v2.0"])


def _require_operator_token(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")


class SimulateRuleBody(BaseModel):
    recommendation: FirewallRecommendation
    idempotency_key: str
    approval_ref: str | None = None
    simulate_verification_fail: bool = False
    simulate_connectivity_degraded: bool = False


@firewall_router.get("/overview")
async def get_overview():
    return get_firewall_service().get_overview()


@firewall_router.get("/profiles")
async def get_profiles():
    return {"providers": get_firewall_service().discover()}


@firewall_router.get("/rules")
async def list_rules(
    search: str = Query(default=""),
    direction: str = Query(default=""),
    limit: int = Query(default=100, ge=1, le=200),
):
    return get_firewall_service().list_rules(search=search, direction=direction, limit=limit)


@firewall_router.get("/baselines")
async def list_baselines(limit: int = Query(default=20, ge=1, le=100)):
    return {"items": get_firewall_service().store.list_baselines(limit=limit)}


@firewall_router.get("/drift")
async def list_drift(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_firewall_service().store.list_drift(limit=limit)}


@firewall_router.get("/recommendations")
async def list_recommendations(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_firewall_service().store.list_recommendations(limit=limit)}


@firewall_router.get("/managed-rules")
async def list_managed_rules(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_firewall_service().store.list_managed_rules(limit=limit)}


@firewall_router.get("/verifications")
async def list_verifications(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_firewall_service().store.list_verifications(limit=limit)}


@firewall_router.get("/rollbacks")
async def list_rollbacks(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_firewall_service().store.list_rollbacks(limit=limit)}


@firewall_router.get("/audit")
async def list_audit(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_firewall_service().store.list_audit(limit=limit)}


@firewall_router.post("/discover", dependencies=[Depends(_require_operator_token)])
async def force_discover():
    return {"providers": get_firewall_service().discover(force=True)}


@firewall_router.post("/baselines/capture", dependencies=[Depends(_require_operator_token)])
async def capture_baseline():
    return get_firewall_service().capture_baseline()


@firewall_router.post("/recommendations/propose", dependencies=[Depends(_require_operator_token)])
async def propose_recommendation(rec: FirewallRecommendation):
    return get_firewall_service().propose_recommendation(rec)


@firewall_router.post("/managed-rules/simulate", dependencies=[Depends(_require_operator_token)])
async def simulate_rule(body: SimulateRuleBody):
    return get_firewall_service().simulate_managed_rule(
        rec=body.recommendation,
        idempotency_key=body.idempotency_key,
        approval_ref=body.approval_ref,
        simulate_verification_fail=body.simulate_verification_fail,
        simulate_connectivity_degraded=body.simulate_connectivity_degraded,
    )


@firewall_router.post("/managed-rules/{rule_id}/expire", dependencies=[Depends(_require_operator_token)])
async def expire_rule(rule_id: str):
    res = get_firewall_service().expire_rule(rule_id)
    if not res["ok"]:
        raise HTTPException(status_code=404, detail=res["error"])
    return res


@firewall_router.post("/managed-rules/{rule_id}/rollback", dependencies=[Depends(_require_operator_token)])
async def rollback_rule(rule_id: str, reason: str = Query(default="Operator rollback")):
    res = get_firewall_service().rollback_rule(rule_id, reason=reason)
    if not res["ok"]:
        raise HTTPException(status_code=404, detail=res["error"])
    return res
