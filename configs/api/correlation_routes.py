"""FastAPI Router for TRINETRA Threat Intelligence & Multi-Signal Correlation.

Endpoints:
- POST /api/v1/correlation/events: Ingest & correlate network telemetry event
- POST /api/v1/correlation/analyze: On-demand multi-signal analysis of an endpoint
- GET /api/v1/correlation/cases: List active threat correlation cases
- GET /api/v1/correlation/cases/{case_id}: Retrieve case details by case ID
- GET /api/v1/correlation/signals: Registry of the 6 independent security signals
- GET /api/v1/correlation/health: Health, status, and telemetry counters
"""

from __future__ import annotations

import logging
import os
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, status

from api.models import (
    CorrelationAnalyzeRequest,
    CorrelationEventRequest,
    CorrelationHealthResponse,
    ThreatAssessmentResponse,
    ThreatCaseResponse,
    ThreatSignalRegistryItem,
)
from shield_rca.threat_intel import (
    SignalType,
    asset_context_store,
    correlation_engine,
    cyberheal_bridge,
    threat_intel_store,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/correlation", tags=["threat_correlation"])

SAFE_MODE: bool = os.getenv("SAFE_MODE", "true").lower() in ("true", "1", "yes")


# ===========================================================================
# 1. Ingest & Correlate Telemetry Event
# ===========================================================================

@router.post(
    "/events",
    response_model=ThreatAssessmentResponse,
    summary="Correlate telemetry event across 6 independent signals",
)
async def correlate_event(req: CorrelationEventRequest):
    """Ingests multi-source event telemetry, evaluates signals, and aggregates evidence."""
    try:
        assessment = correlation_engine.correlate_event(
            target_ip=req.target_ip,
            target_port=req.target_port,
            protocol=req.protocol or "TCP",
            horizon_residuals=req.horizon_residuals,
            aggregate_residual=req.aggregate_residual,
            group_contributions=req.group_contributions,
            sentinel_detected=req.sentinel_detected,
            sentinel_rule_id=req.sentinel_rule_id,
            sentinel_signature=req.sentinel_signature,
            sentinel_confidence=req.sentinel_confidence,
            detector_scores=req.detector_scores,
            syn_ack_ratio=req.syn_ack_ratio,
            flows_per_sec=req.flows_per_sec,
            distinct_dst_ips=req.distinct_dst_ips,
            unusual_port_detected=req.unusual_port_detected,
            observable=req.observable or req.target_ip,
            metadata=req.metadata,
        )

        # Route through CyberHeal bridge (in SAFE_MODE)
        await cyberheal_bridge.route_assessment(assessment, metadata=req.metadata)

        return ThreatAssessmentResponse(**assessment.to_dict())
    except Exception as e:
        logger.error(f"Error in correlate_event: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal correlation engine error.",
        )


# ===========================================================================
# 2. On-Demand Analysis of an Endpoint / Observable
# ===========================================================================

@router.post(
    "/analyze",
    response_model=ThreatAssessmentResponse,
    summary="On-demand multi-signal analysis of an endpoint observable",
)
async def analyze_observable(req: CorrelationAnalyzeRequest):
    """Performs instant multi-signal correlation audit for a target IP or domain."""
    try:
        assessment = correlation_engine.correlate_event(
            target_ip=req.target_ip,
            target_port=req.target_port,
            observable=req.observable or req.target_ip,
        )
        return ThreatAssessmentResponse(**assessment.to_dict())
    except Exception as e:
        logger.error(f"Error in analyze_observable: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal correlation analysis error.",
        )


# ===========================================================================
# 3. List Active Threat Cases
# ===========================================================================

@router.get(
    "/cases",
    response_model=List[ThreatCaseResponse],
    summary="List active threat correlation cases",
)
async def list_cases(limit: int = Query(default=50, ge=1, le=200)):
    """Retrieve active grouped threat cases."""
    cases = correlation_engine.get_active_cases(limit=limit)
    return [ThreatCaseResponse(**c.to_dict()) for c in cases]


# ===========================================================================
# 4. Get Case Details by Case ID
# ===========================================================================

@router.get(
    "/cases/{case_id}",
    response_model=ThreatCaseResponse,
    summary="Retrieve details of a specific threat case",
)
async def get_case(case_id: str):
    """Retrieve case details and latest assessment."""
    case = correlation_engine.get_case(case_id)
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Threat case '{case_id}' not found",
        )
    return ThreatCaseResponse(**case.to_dict())


# ===========================================================================
# 5. Signal Registry
# ===========================================================================

@router.get(
    "/signals",
    response_model=List[ThreatSignalRegistryItem],
    summary="Get registry of 6 independent security signals",
)
async def get_signal_registry():
    """Retrieve metadata and schema for the 6 independent security signals."""
    registry = [
        ThreatSignalRegistryItem(
            id="SIGNAL_A",
            name="World Model Predictive Anomaly Signal",
            signal_type=SignalType.SIGNAL_A_WORLD_MODEL.value,
            description="Forecasting residuals across horizons k=1,3,5; group attributions; trajectory divergence. (Treated as uncalibrated anomaly indicator).",
            status="ACTIVE",
            properties=["horizon_residuals", "aggregate_residual", "group_contributions", "horizon_escalating"],
        ),
        ThreatSignalRegistryItem(
            id="SIGNAL_B",
            name="Sentinel Detection Signal",
            signal_type=SignalType.SIGNAL_B_SENTINEL.value,
            description="Known signature and rule-based detector hits, confidence levels, and provenance.",
            status="ACTIVE",
            properties=["rule_id", "signature_name", "detector_scores", "confidence"],
        ),
        ThreatSignalRegistryItem(
            id="SIGNAL_C",
            name="Temporal Progression Signal",
            signal_type=SignalType.SIGNAL_C_TEMPORAL_PROGRESSION.value,
            description="Multi-window persistence, score trend acceleration, and regime shift tracking.",
            status="ACTIVE",
            properties=["consecutive_anomalies", "persistence_threshold", "score_trend", "is_persistent"],
        ),
        ThreatSignalRegistryItem(
            id="SIGNAL_D",
            name="Network Behaviour Signal",
            signal_type=SignalType.SIGNAL_D_NETWORK_BEHAVIOUR.value,
            description="Empirical network-behavioral metrics: SYN/ACK ratio, flow burst rate, fan-out probe count.",
            status="ACTIVE",
            properties=["syn_ack_ratio", "flows_per_sec", "distinct_dst_ips", "unusual_port_detected"],
        ),
        ThreatSignalRegistryItem(
            id="SIGNAL_E",
            name="Threat Intelligence Signal",
            signal_type=SignalType.SIGNAL_E_THREAT_INTEL.value,
            description="Local/offline indicator matches (IP, CIDR, domain, hash) with TTL check and confidence.",
            status="ACTIVE",
            properties=["matched", "source", "tags", "confidence", "expires_at"],
        ),
        ThreatSignalRegistryItem(
            id="SIGNAL_F",
            name="Endpoint & Asset Context Signal",
            signal_type=SignalType.SIGNAL_F_ASSET_CONTEXT.value,
            description="Criticality rating, role, allowlists, and active maintenance window suppression.",
            status="ACTIVE",
            properties=["criticality", "role", "is_critical_infrastructure", "in_maintenance", "contradicts_threat"],
        ),
    ]
    return registry


# ===========================================================================
# 6. Correlation Engine Health & Telemetry
# ===========================================================================

@router.get(
    "/health",
    response_model=CorrelationHealthResponse,
    summary="Get correlation engine health and telemetry counts",
)
async def get_correlation_health():
    """Retrieve operational status, active cases count, and IOC/asset metrics."""
    cases = correlation_engine.get_active_cases(limit=1000)
    indicators = threat_intel_store.get_all_indicators(include_expired=False)
    assets_count = len(asset_context_store._assets)

    return CorrelationHealthResponse(
        status="HEALTHY",
        engine_active=True,
        correlation_window_seconds=correlation_engine.window_sec,
        total_cases=len(cases),
        total_indicators=len(indicators),
        total_assets=assets_count,
        safe_mode=SAFE_MODE,
    )


@router.get(
    "/iocs",
    summary="List local/offline Threat Intelligence IOC indicators",
)
async def list_iocs(include_expired: bool = Query(default=True)):
    """Return local IOC feed records from ThreatIntelStore."""
    indicators = threat_intel_store.get_all_indicators(include_expired=include_expired)
    res = []
    for ind in indicators:
        d = ind.to_dict()
        d["is_expired"] = ind.is_expired()
        res.append(d)
    return res


@router.get(
    "/assets",
    summary="List registered Endpoint & Asset Context profiles",
)
async def list_assets():
    """Return registered asset profiles and maintenance windows."""
    assets = list(asset_context_store._assets.values())
    res = []
    for a in assets:
        d = a.to_dict()
        maint = a.in_maintenance()
        d["currently_in_maintenance"] = maint is not None
        d["active_maintenance_reason"] = maint.reason if maint else None
        res.append(d)
    return res

