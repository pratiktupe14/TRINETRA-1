from fastapi import APIRouter, BackgroundTasks, HTTPException
from typing import List
import yaml
import sys
import os

# Import Supabase and Models
from shield_rca.agents import supabase
from shield_rca.langgraph_core import ShieldLangGraph, AgentState
from .models import (
    IncidentResponse, IncidentDetailsResponse, LogResponse, RunPipelineResponse
)
from .auth import verify_supabase_token
from fastapi import Depends
from loguru import logger
from .ingestion import simulation_engine, ingestor, ENABLE_SIMULATION
from .tracing import omium_tracer
import time

router = APIRouter()

from .worker import execute_pipeline_task

@router.post("/run", response_model=RunPipelineResponse)
async def run_pipeline(background_tasks: BackgroundTasks, current_user = Depends(verify_supabase_token)):
    """Triggers the multi-agent pipeline and returns the new incident ID instantly. Requires Authentication."""
    if not supabase:
        raise HTTPException(status_code=503, detail={"status": "OFFLINE_CLOUD_DISABLED", "message": "Optional Supabase mirror unconfigured in offline mode."})

    try:
        res = supabase.table("incidents").insert({
            "title": "API Triggered Cyber Attack",
            "severity": "HIGH",
            "status": "INVESTIGATING",
            "user_id": current_user.id
        }).execute()
        
        incident_id = res.data[0]['id']
        
        # Dispatch the pipeline execution to the robust Celery Redis Queue
        execute_pipeline_task.delay(incident_id)
        
        return RunPipelineResponse(message="Pipeline queued successfully", incident_id=incident_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/incidents", response_model=List[IncidentResponse])
async def get_incidents():
    """Returns a list of all incidents (HTTP 503 when optional cloud Supabase mirror is offline)."""
    if not supabase:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "OFFLINE_CLOUD_DISABLED",
                "message": "Optional Supabase cloud mirror is unconfigured in offline mode. Use /api/v1/incidents for local SQLite incidents.",
            },
        )
        
    res = supabase.table("incidents").select("*").order("created_at", desc=True).execute()
    return res.data

@router.get("/incidents/{incident_id}", response_model=IncidentDetailsResponse)
async def get_incident_details(incident_id: str):
    """Returns full details of an incident including anomalies, root causes, and actions."""
    if not supabase:
        raise HTTPException(status_code=503, detail={"status": "OFFLINE_CLOUD_DISABLED", "message": "Optional Supabase mirror unconfigured in offline mode."})
        
    incident_res = supabase.table("incidents").select("*").eq("id", incident_id).execute()
    if not incident_res.data:
        raise HTTPException(status_code=404, detail="Incident not found")
        
    anomalies = supabase.table("anomalies").select("*").eq("incident_id", incident_id).execute().data
    root_causes = supabase.table("root_causes").select("*").eq("incident_id", incident_id).execute().data
    actions = supabase.table("actions").select("*").eq("incident_id", incident_id).execute().data
    logs = supabase.table("logs").select("*").eq("incident_id", incident_id).order("timestamp", desc=False).execute().data

    return IncidentDetailsResponse(
        incident=incident_res.data[0],
        anomalies=anomalies,
        root_causes=root_causes,
        actions=actions,
        logs=logs
    )

@router.get("/logs/{incident_id}", response_model=List[LogResponse])
async def get_logs(incident_id: str):
    """Returns only the logs for a specific incident."""
    if not supabase:
        raise HTTPException(status_code=503, detail={"status": "OFFLINE_CLOUD_DISABLED", "message": "Optional Supabase mirror unconfigured in offline mode."})
        
    res = supabase.table("logs").select("*").eq("incident_id", incident_id).order("timestamp", desc=False).execute()
    return res.data

# --- SIMULATION ENDPOINTS ---

@router.post("/simulate/bruteforce")
async def sim_bruteforce():
    incident_id = simulation_engine.simulate_brute_force()
    if not incident_id:
        raise HTTPException(status_code=400, detail="Simulation disabled or failed")
    return {"message": "Simulation triggered", "id": incident_id}

@router.post("/simulate/service-down")
async def sim_service_down():
    incident_id = simulation_engine.simulate_service_down()
    if not incident_id:
        raise HTTPException(status_code=400, detail="Simulation disabled or failed")
    return {"message": "Simulation triggered", "id": incident_id}

@router.post("/simulate/edge-anomaly")
async def sim_edge_anomaly():
    incident_id = simulation_engine.simulate_edge_anomaly()
    if not incident_id:
        raise HTTPException(status_code=400, detail="Simulation disabled or failed")
    return {"message": "Simulation triggered", "id": incident_id}

# --- TRACE EXPORT & REPLAY ENDPOINTS ---

import asyncio
from typing import Optional
from api.security import sanitize_filename_token, validate_ip_or_host
from pydantic import BaseModel, Field, field_validator


class LegacyTraceReplayRequest(BaseModel):
    trace_id: Optional[str] = Field(default=None, max_length=64)
    event_type: str = Field(default="Unknown", max_length=128)
    pipeline: List[dict] = Field(default_factory=list, max_length=50)


class LegacyWebhookSecurityEventRequest(BaseModel):
    ip: str = Field(..., min_length=1, max_length=253)
    failedAttempts: Optional[int] = Field(default=None, ge=0, le=1000000)
    type: str = Field(default="WEBHOOK_ALERT", max_length=64)
    severity: str = Field(default="HIGH", max_length=16)
    is_simulated: bool = Field(default=False)

    @field_validator("ip")
    @classmethod
    def check_ip(cls, v: str) -> str:
        return validate_ip_or_host(v, "ip")


@router.get("/trace/export/{incident_id}")
async def export_trace(incident_id: str):
    """Export a safe local trace file by incident ID."""
    import json
    from pathlib import Path
    safe_id = sanitize_filename_token(incident_id, fallback="unknown")
    trace_file = (Path("traces").resolve() / f"{safe_id}_trace.json").resolve()
    if Path("traces").resolve() not in trace_file.parents or not trace_file.is_file():
        raise HTTPException(status_code=404, detail="Trace not found for this incident")
    try:
        return json.loads(trace_file.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Unable to load trace record.") from exc

@router.post("/trace/replay")
async def replay_trace(trace_data: LegacyTraceReplayRequest):
    """Replay an uploaded trace file asynchronously without blocking the event loop."""
    logger.info(f"Replaying trace: {trace_data.trace_id}")

    for step in trace_data.pipeline:
        logger.info(f"[REPLAY] Execution Step: {step.get('step')} | Status: {step.get('status')}")
        await asyncio.sleep(0.05)

    incident_id = ingestor._trigger_incident(
        title=f"[TRACE REPLAY] {trace_data.event_type}",
        issue_type=trace_data.event_type,
        severity="HIGH",
        source_ip="127.0.0.1",
        is_simulated=True
    )

    if not incident_id:
        raise HTTPException(status_code=500, detail="Failed to replay trace into dashboard")

    return {"message": "Trace replayed successfully into dashboard", "incident_id": incident_id}

# --- WEBHOOK ENDPOINT ---

@router.post("/webhook/security-event")
async def webhook_security_event(payload: LegacyWebhookSecurityEventRequest):
    """External Webhook to trigger the Multi-Agent SOC Pipeline"""
    logger.info(f"Received Webhook Event for {payload.ip} ({payload.type})")

    if payload.failedAttempts is not None:
        if payload.failedAttempts > 5:
            event_type = "BRUTE_FORCE"
            severity = "HIGH"
        else:
            event_type = "LOW_RISK_EVENT"
            severity = "LOW"
    else:
        event_type = payload.type
        severity = payload.severity.upper() if payload.severity.upper() in ("LOW", "MEDIUM", "HIGH", "CRITICAL") else "HIGH"
        
    is_simulated = bool(payload.is_simulated)

    incident_id = ingestor._trigger_incident(
        title=f"Webhook Alert: {event_type}",
        issue_type=event_type,
        severity=severity,
        source_ip=payload.ip,
        is_simulated=is_simulated,
        source="webhook"
    )
    
    if not incident_id:
        raise HTTPException(status_code=500, detail="Failed to process webhook")
        
    return {"status": "accepted", "incident_id": incident_id, "message": "Multi-agent pipeline triggered"}



