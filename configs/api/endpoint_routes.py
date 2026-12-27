"""Versioned FastAPI Routes for TRINETRA v2.0 Phase 7.1 Endpoint Intelligence.

Strictly read-only endpoint monitoring API:
- Zero process termination, service restarts, firewall writes, or file mutations.
- All mutating/control endpoints enforce mandatory local operator token auth (`HTTP 401`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from api.security import verify_sensitive_operator_token
from shield_rca.v2.endpoint import get_endpoint_service

endpoint_router = APIRouter(prefix="/api/v1/endpoint", tags=["Endpoint Intelligence v2.0"])


def _require_operator_token(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")


class StartMonitoringRequest(BaseModel):
    interval_s: float = Field(default=10.0, ge=5.0, le=300.0)


class RegisterFimRootRequest(BaseModel):
    root_path: str = Field(..., min_length=2, max_length=512)
    authorized: bool = Field(default=False)


@endpoint_router.get("/status")
async def get_status():
    svc = get_endpoint_service()
    ov = svc.get_overview()
    return {
        "monitoring_active": ov["monitoring_active"],
        "read_only": True,
        "safe_mode": True,
        "telemetry_age_s": ov["telemetry_age_s"],
        "stale": ov["stale"],
        "registered_devices_count": ov["registered_devices_count"],
        "collectors": ov["collectors"],
    }


@endpoint_router.get("/overview")
async def get_overview():
    return get_endpoint_service().get_overview()


@endpoint_router.get("/devices")
async def list_devices():
    svc = get_endpoint_service()
    svc.ensure_snapshot()
    return {"devices": svc.store.list_devices()}


@endpoint_router.get("/processes")
async def list_processes(limit: int = Query(default=100, ge=1, le=250), search: str = Query(default="")):
    svc = get_endpoint_service()
    svc.ensure_snapshot()
    procs = list(svc._last_processes)
    if search.strip():
        q = search.strip().lower()
        procs = [p for p in procs if q in str(p.get("name", "")).lower() or q == str(p.get("pid", ""))]
    return {"total": len(procs), "items": procs[:limit], "read_only": True}


@endpoint_router.get("/processes/tree")
async def get_process_tree():
    return get_endpoint_service().get_process_tree()


@endpoint_router.get("/services")
async def list_services(limit: int = Query(default=100, ge=1, le=200), search: str = Query(default="")):
    svc = get_endpoint_service()
    svc.ensure_snapshot()
    svcs = list(svc._last_services)
    if search.strip():
        q = search.strip().lower()
        svcs = [s for s in svcs if q in str(s.get("service_name", "")).lower() or q in str(s.get("display_name", "")).lower()]
    return {"total": len(svcs), "items": svcs[:limit], "read_only": True}


@endpoint_router.get("/resources")
async def get_resources(limit: int = Query(default=60, ge=1, le=500)):
    svc = get_endpoint_service()
    svc.ensure_snapshot()
    return {"current": svc._last_resources, "health": svc._last_health, "history": svc.store.get_resource_history(limit=limit)}


@endpoint_router.get("/connections")
async def list_connections(limit: int = Query(default=100, ge=1, le=250)):
    svc = get_endpoint_service()
    svc.ensure_snapshot()
    return {"total": len(svc._last_connections), "items": svc._last_connections[:limit]}


@endpoint_router.get("/software")
async def list_software(limit: int = Query(default=100, ge=1, le=200)):
    svc = get_endpoint_service()
    svc.ensure_snapshot()
    return {"total": len(svc._last_software), "items": svc._last_software[:limit]}


@endpoint_router.get("/posture")
async def get_security_posture():
    svc = get_endpoint_service()
    svc.ensure_snapshot()
    return {
        "antivirus": svc._last_av,
        "firewall": svc._last_fw,
        "health": svc._last_health,
        "read_only": True,
        "safe_mode": True,
    }


@endpoint_router.get("/fim/roots")
async def list_fim_roots():
    return {"roots": get_endpoint_service().fim.list_roots()}


@endpoint_router.get("/fim/events")
async def list_fim_events(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_endpoint_service().store.list_fim_events(limit=limit)}


@endpoint_router.get("/events")
async def list_security_events(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_endpoint_service().store.list_security_events(limit=limit)}


@endpoint_router.get("/anomalies")
async def list_anomalies(limit: int = Query(default=100, ge=1, le=500)):
    return {"items": get_endpoint_service().store.list_anomalies(limit=limit)}


@endpoint_router.get("/correlate")
async def get_correlation():
    return get_endpoint_service().get_correlation()


@endpoint_router.post("/collect-once", dependencies=[Depends(_require_operator_token)])
async def trigger_collect_once():
    return get_endpoint_service().collect_once()


@endpoint_router.post("/start", dependencies=[Depends(_require_operator_token)])
async def start_monitoring(req: StartMonitoringRequest):
    return get_endpoint_service().start(interval_s=req.interval_s)


@endpoint_router.post("/stop", dependencies=[Depends(_require_operator_token)])
async def stop_monitoring():
    return get_endpoint_service().stop()


@endpoint_router.post("/fim/roots", dependencies=[Depends(_require_operator_token)])
async def register_fim_root(req: RegisterFimRootRequest):
    if not req.authorized:
        raise HTTPException(status_code=403, detail="Explicit operator authorization required to monitor a directory.")
    try:
        key = get_endpoint_service().fim.register_root(req.root_path)
        return {"registered": True, "root_path": key}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@endpoint_router.post("/fim/scan", dependencies=[Depends(_require_operator_token)])
async def trigger_fim_scan():
    svc = get_endpoint_service()
    svc.ensure_snapshot()
    events = svc.fim.scan_all()
    if events:
        svc.store.record_fim_events(svc._last_device.get("device_id", "LOCAL-UNKNOWN"), events)
    return {"events_detected": len(events), "events": events}
