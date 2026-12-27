"""Live Network Monitoring and Streaming FastAPI Routes for TRINETRA / CyberHeal AI.

Exposes versioned endpoints (/api/v1/monitor/*) for:
- Discovering local host network interfaces (/interfaces).
- Starting, stopping, pausing, and resuming continuous monitoring sessions (/start, /stop, /pause, /resume).
- Querying live operational status, health, and flow metrics (/status, /health, /flows).
- Querying recent rolling forecast history (/predictions).
- Real-time WebSocket event streaming (/ws) with client backpressure protection.

Response Integrity & Safety:
- Direct binding to RealtimeFlowAggregator, TemporalWindowEngine, and PredictiveService.
- Zero synthetic mock data; strictly real packets or deterministic local PCAP replay.
- Fully operational offline without cloud or external API dependencies.
- Enforces SAFE_MODE=True across all continuous operations.
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import time
from api.security import (
    MAX_WS_CLIENTS,
    consume_ws_ticket,
    is_origin_allowed,
    validate_pcap_path,
    verify_optional_local_token,
    verify_role,
    verify_sensitive_operator_token,
)
from typing import Any, Literal

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from shield_rca.streaming import (
    CaptureAuthorizationError,
    CaptureMode,
    CaptureResourceError,
    CaptureStatus,
    MonitoringConfig,
    MonitoringEvent,
    get_available_interfaces,
    get_available_interfaces_detailed,
    live_authorization_gate,
    live_monitoring_service,
    probe_capture_readiness,
)

from .models import (
    FlowStatsResponse,
    MonitorHealthResponse,
    MonitorStartRequest,
    MonitorStatusResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/monitor", tags=["Live Network Monitoring & Streaming"])


class LiveAuthorizeRequest(BaseModel):
    interface: str = Field(..., min_length=1, max_length=256)
    authorized_scope: str = Field(default="LOCAL_HOST_PASSIVE", max_length=64)
    owner_confirmed: bool = Field(default=False)
    passive_only_confirmed: bool = Field(default=False)
    metadata_only_confirmed: bool = Field(default=False)
    max_duration_seconds: int = Field(default=300, ge=10, le=1800)
    max_retention_rows: int = Field(default=2000, ge=50, le=5000)
    live_shadow_allowed: bool = Field(default=False)
    operator_id: str = Field(default="soc_operator", min_length=2, max_length=64)


class LiveRevokeRequest(BaseModel):
    reason: str = Field(default="Operator revoked live capture grant", min_length=2, max_length=200)


# ---------------------------------------------------------------------------
# Interface Enumeration & Live Capture Readiness / Authorization
# ---------------------------------------------------------------------------


@router.get(
    "/interfaces",
    summary="List available network interfaces",
    response_description="Array of host network interfaces detected by the OS",
)
async def list_interfaces() -> list[dict[str, Any]]:
    """Enumerate deduplicated network interfaces with IPv4/IPv6, link speed, and readiness."""
    try:
        detailed = get_available_interfaces_detailed()
        return detailed if detailed else get_available_interfaces()
    except Exception as exc:
        logger.error("Failed to enumerate network interfaces: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to enumerate network interfaces: {exc}",
        )


@router.get("/readiness", summary="Windows/OS capture readiness diagnostics & resource gates")
async def get_capture_readiness() -> dict[str, Any]:
    return {
        "readiness": probe_capture_readiness(),
        "authorization": live_authorization_gate.get_status(),
        "safe_mode": True,
    }


@router.post("/live/authorize", summary="Authorize bounded passive live interface observation (Operator Auth)")
async def authorize_live_capture(request: Request, body: LiveAuthorizeRequest) -> dict[str, Any]:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Valid operator token required.")
    if not verify_role(request.headers, ("operator",)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Operator role required for live capture authorization.")
    try:
        grant = live_authorization_gate.authorize(
            operator_id=body.operator_id,
            interface=body.interface,
            authorized_scope=body.authorized_scope,
            owner_confirmed=body.owner_confirmed,
            passive_only_confirmed=body.passive_only_confirmed,
            metadata_only_confirmed=body.metadata_only_confirmed,
            max_duration_seconds=body.max_duration_seconds,
            max_retention_rows=body.max_retention_rows,
            live_shadow_allowed=body.live_shadow_allowed,
        )
        return {
            "authorized": True,
            "grant": grant.to_dict(),
            "readiness": probe_capture_readiness(),
            "safe_mode": True,
        }
    except CaptureAuthorizationError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))


@router.post("/live/revoke", summary="Revoke live capture authorization and stop active live capture (Operator Auth)")
async def revoke_live_capture(request: Request, body: LiveRevokeRequest | None = None) -> dict[str, Any]:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Valid operator token required.")
    if not verify_role(request.headers, ("operator",)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Operator role required.")
    b = body or LiveRevokeRequest()
    if live_monitoring_service.config and live_monitoring_service.config.mode == CaptureMode.LIVE_INTERFACE:
        live_monitoring_service.stop_monitoring()
    return live_authorization_gate.revoke(reason=b.reason)


@router.get("/live/status", summary="Combined live capture readiness, authorization, monitor health, and shadow status")
async def get_live_consolidated_status(request: Request) -> dict[str, Any]:
    from shield_rca.world_model.shadow_intelligence_service import shadow_intelligence_service

    live_preds = shadow_intelligence_service.store.query_predictions(limit=5, domain="live_280d")
    return {
        "monitor_status": live_monitoring_service.get_status(),
        "monitor_health": live_monitoring_service.get_health(),
        "flow_stats": live_monitoring_service.get_flow_stats(),
        "readiness": probe_capture_readiness(),
        "authorization": live_authorization_gate.get_status(),
        "shadow_status": shadow_intelligence_service.get_status(),
        "latest_live_shadow": live_preds["items"][0] if live_preds["items"] else None,
        "safe_mode": True,
    }


@router.get("/live/export", summary="Authenticated metadata-only session flows & summary export (JSON/CSV)")
async def export_live_session_stats(
    request: Request,
    fmt: Literal["json", "csv"] = Query(default="json"),
    limit: int = Query(default=200, ge=1, le=500),
):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authenticated operator token required.")
    if not verify_role(request.headers, ("operator", "auditor")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Operator or auditor role required for telemetry export.")
    flows = live_monitoring_service.get_recent_flows(limit=limit)
    st = live_monitoring_service.get_status()
    if fmt == "csv":
        buf = io.StringIO()
        fields = [
            "flow_id", "src_ip", "src_port", "dst_ip", "dst_port", "protocol_name",
            "ip_version", "flow_direction", "termination_status", "packet_count",
            "byte_count", "duration_s", "flow_start_time", "flow_end_time", "payload_stripped",
        ]
        writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in flows:
            writer.writerow(row)
        return PlainTextResponse(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="trinetra_live_session_flows.csv"'},
        )
    return JSONResponse(
        content={"safe_mode": True, "payload_stripped": True, "monitor_status": st, "flows": flows},
        headers={"Content-Disposition": 'attachment; filename="trinetra_live_session_stats.json"'},
    )


@router.get("/live/shadow/predictions", summary="Authenticated live_280d shadow telemetry observations")
async def get_live_shadow_predictions(
    request: Request,
    limit: int = Query(default=25, ge=1, le=200),
) -> dict[str, Any]:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authenticated operator token required.")
    if not verify_role(request.headers, ("operator", "auditor", "analyst")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Authorized role required.")
    from shield_rca.world_model.shadow_intelligence_service import shadow_intelligence_service

    return shadow_intelligence_service.store.query_predictions(limit=limit, offset=0, domain="live_280d")


# ---------------------------------------------------------------------------
# Monitoring Session Lifecycle Controls
# ---------------------------------------------------------------------------


@router.post(
    "/start",
    response_model=MonitorStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Start continuous network monitoring",
    response_description="Operational status of the started monitoring session",
)
async def start_monitoring(http_request: Request, request: MonitorStartRequest) -> dict[str, Any]:
    """Start continuous packet capture, flow aggregation, and predictive forecasting.

    Supports:
    - LIVE_INTERFACE: requires operator authentication, explicit authorization grant, readiness & resource gates.
    - PCAP_REPLAY: continuously streams packets from a local PCAP file for offline testing.
    """
    mode_str = request.mode.strip().upper() if request.mode else "LIVE_INTERFACE"
    if mode_str == "LIVE_INTERFACE":
        if not request.interface:
            available = get_available_interfaces()
            names = [iface.get("name") for iface in available]
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "An interface name or description must be provided for LIVE_INTERFACE mode. "
                    f"Available interfaces: {names}"
                ),
            )
        if not verify_sensitive_operator_token(http_request.headers):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authenticated operator token required for LIVE_INTERFACE monitoring.")
        if not verify_role(http_request.headers, ("operator",)):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Operator role required to start LIVE_INTERFACE capture.")
        mode = CaptureMode.LIVE_INTERFACE
    elif mode_str == "PCAP_REPLAY":
        if not request.pcap_path:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="pcap_path must be specified for PCAP_REPLAY mode.",
            )
        resolved_pcap = validate_pcap_path(request.pcap_path)
        mode = CaptureMode.PCAP_REPLAY
        request.pcap_path = str(resolved_pcap)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported capture mode: '{request.mode}'. Choose 'LIVE_INTERFACE' or 'PCAP_REPLAY'.",
        )

    horizons = request.horizons or [1, 3, 5]
    for h in horizons:
        if h < 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Forecast horizons must be positive integers, got {h}",
            )

    config = MonitoringConfig(
        mode=mode,
        interface=request.interface,
        pcap_path=request.pcap_path,
        bpf_filter=request.bpf_filter or "ip",
        window_size=request.window_size or 20,
        stride=request.stride or 1,
        idle_timeout_s=request.idle_timeout_s or 30.0,
        active_timeout_s=request.active_timeout_s or 120.0,
        max_active_flows=request.max_active_flows or 10000,
        horizons=horizons,
        asset_criticality=request.asset_criticality or "MEDIUM",
        action_safety=request.action_safety or "SAFE",
        target_ip=request.target_ip,
        top_k=request.top_k or 5,
        replay_speed=request.replay_speed or 0.0,
        max_packets=request.max_packets,
    )

    try:
        return live_monitoring_service.start_monitoring(config)
    except CaptureAuthorizationError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except CaptureResourceError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )
    except Exception as exc:
        logger.exception("Failed to start monitoring session: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start monitoring session due to an internal capture initialization error.",
        )


@router.post(
    "/stop",
    response_model=MonitorStatusResponse,
    summary="Stop continuous network monitoring",
    response_description="Final status and cumulative telemetry after shutdown",
)
async def stop_monitoring() -> dict[str, Any]:
    """Gracefully terminate the active network monitoring session.

    Flushes remaining flows, shuts down packet capture, stops background worker threads,
    and returns cumulative telemetry.
    """
    try:
        return live_monitoring_service.stop_monitoring()
    except Exception as exc:
        logger.error("Error stopping monitoring session: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error stopping monitoring session: {exc}",
        )


@router.post(
    "/pause",
    response_model=MonitorStatusResponse,
    summary="Pause continuous packet capture",
    response_description="Status after pause operation",
)
async def pause_monitoring() -> dict[str, Any]:
    """Temporarily pause packet capture while retaining in-memory flow tables and windows."""
    try:
        return live_monitoring_service.pause_monitoring()
    except Exception as exc:
        logger.error("Error pausing monitoring: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error pausing monitoring: {exc}",
        )


@router.post(
    "/resume",
    response_model=MonitorStatusResponse,
    summary="Resume paused packet capture",
    response_description="Status after resume operation",
)
async def resume_monitoring() -> dict[str, Any]:
    """Resume continuous packet ingestion after being paused."""
    try:
        return live_monitoring_service.resume_monitoring()
    except Exception as exc:
        logger.error("Error resuming monitoring: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error resuming monitoring: {exc}",
        )


# ---------------------------------------------------------------------------
# Telemetry, Status & Health Endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/status",
    response_model=MonitorStatusResponse,
    summary="Get active monitoring status",
    response_description="Current operational status and throughput metrics",
)
async def get_status() -> dict[str, Any]:
    """Return operational state, packet count, flow count, and window processing statistics."""
    return live_monitoring_service.get_status()


@router.get(
    "/health",
    response_model=MonitorHealthResponse,
    summary="Get monitoring system health metrics",
    response_description="Resource usage and health diagnosis",
)
async def get_health() -> dict[str, Any]:
    """Return system resource metrics including process memory RSS, CPU percentage,

    packet queue depth, packet drop rate, and active WebSocket subscriber count.
    """
    return live_monitoring_service.get_health()


@router.get(
    "/flows",
    response_model=FlowStatsResponse,
    summary="Get flow table statistics",
    response_description="Active, completed, and protocol-specific flow counts",
)
async def get_flows() -> dict[str, Any]:
    """Return live flow aggregation metrics from the active flow table."""
    return live_monitoring_service.get_flow_stats()


@router.get(
    "/predictions",
    summary="Get recent rolling predictions",
    response_description="Chronological sequence of recent window forecasts and risk scores",
)
async def get_predictions(
    limit: int = Query(default=50, ge=1, le=500, description="Maximum number of historical predictions to retrieve"),
) -> list[dict[str, Any]]:
    """Return recent forecasts, risk trajectories, attack-stage attributions,

    and trigger gate decisions from the in-memory ring buffer.
    """
    return live_monitoring_service.get_recent_predictions(limit=limit)


# ---------------------------------------------------------------------------
# Real-Time WebSocket Streaming Endpoint
# ---------------------------------------------------------------------------


@router.websocket("/ws")
async def websocket_monitoring(websocket: WebSocket) -> None:
    """Real-time bi-directional WebSocket event feed for live network monitoring.

    Broadcasts events including:
    - MONITORING_STARTED, MONITORING_STOPPED, MONITORING_PAUSED, MONITORING_RESUMED
    - FLOW_STATISTICS_UPDATED, TEMPORAL_WINDOW_COMPLETED
    - PREDICTION_GENERATED, RISK_LEVEL_CHANGED, ATTACK_STAGE_CHANGED, TRIGGER_DECISION
    - CAPTURE_HEALTH_WARNING, CAPTURE_PACKET_DROPPED, ERROR_ALERT

    Features bounded client queue with automatic drop-oldest backpressure protection
    to prevent slow clients from causing memory leaks.
    """
    origin = websocket.headers.get("origin")
    if origin and not is_origin_allowed(origin):
        await websocket.close(code=1008)
        return
    ws_ticket = websocket.query_params.get("ticket")
    if not (verify_optional_local_token(websocket.headers) or consume_ws_ticket(ws_ticket)):
        await websocket.close(code=1008)
        return
    if len(live_monitoring_service._ws_listeners) >= MAX_WS_CLIENTS:
        await websocket.close(code=1013)
        return

    await websocket.accept()

    # Bounded queue (max 200 events) for this connected client
    client_queue: asyncio.Queue[MonitoringEvent] = asyncio.Queue(maxsize=200)
    live_monitoring_service.register_ws_listener(client_queue)

    logger.info("WebSocket client connected to /api/v1/monitor/ws")

    # Send initial connection confirmation event
    initial_event = {
        "schema_version": "4.4",
        "session_id": live_monitoring_service.session_id,
        "seq": 0,
        "event_type": "CLIENT_CONNECTED",
        "data": {
            "status": live_monitoring_service.status.value,
            "message": "Connected to TRINETRA Live Network Streaming Feed",
            "safe_mode": True,
        },
        "severity": "INFO",
    }
    await websocket.send_json(initial_event)

    last_hb = time.monotonic()
    sent_in_window = 0
    window_start_t = time.monotonic()
    try:
        while True:
            try:
                event = await asyncio.wait_for(client_queue.get(), timeout=1.0)
                now_m = time.monotonic()
                if now_m - window_start_t >= 1.0:
                    window_start_t = now_m
                    sent_in_window = 0
                if sent_in_window >= 60:
                    # Per-client rate limit protection (max 60 events/sec pushed)
                    continue
                sent_in_window += 1
                last_hb = now_m
                await websocket.send_json(event.to_dict())
            except asyncio.TimeoutError:
                now_m = time.monotonic()
                if (now_m - last_hb) >= 15.0:
                    last_hb = now_m
                    await websocket.send_json({
                        "event_id": f"HB-{int(now_m * 1000)}",
                        "schema_version": "6.6.0",
                        "session_id": live_monitoring_service.session_id,
                        "seq": live_monitoring_service._event_seq,
                        "event_type": "WS_HEARTBEAT",
                        "timestamp": time.time(),
                        "severity": "INFO",
                        "data": {"status": live_monitoring_service.status.value, "safe_mode": True},
                    })
                continue
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected from /api/v1/monitor/ws")
    except Exception as exc:
        logger.warning("WebSocket client connection error: %s", exc)
    finally:
        live_monitoring_service.unregister_ws_listener(client_queue)

