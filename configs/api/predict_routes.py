"""Predictive Intelligence FastAPI Routes for TRINETRA / CyberHeal AI.

Exposes versioned endpoints (/api/v1/predict/*) for:
- PCAP and CSV telemetry upload and predictive analysis.
- Single-flow and direct state predictive analysis.
- Granular forecast, risk estimation, attack stage mapping, and explainability.
- Safety-first trigger gate evaluation and incident handoff.

Strict Response Integrity:
- Returns only genuine computed values derived from PyTorch model weights and state telemetry.
- Zero mock data or fabricated probabilities.
- Reuses the unified PredictiveService pipeline.
"""

from __future__ import annotations

from api.security import (
    MAX_CSV_COLS,
    MAX_CSV_ROWS,
    read_bounded_upload,
    validate_ip_or_host,
    validate_pcap_magic,
)
import logging
from typing import Any, Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse

from shield_rca.world_model.service import (
    CorruptedTelemetryError,
    InsufficientTelemetryError,
    InvalidStateDimensionError,
    MissingModelCheckpointError,
    PredictivePipelineError,
    UnsupportedTelemetryFormatError,
    predictive_service,
)

from .models import (
    AttackStageRequest,
    ExplainabilityRequest,
    ForecastRequest,
    PredictiveErrorResponse,
    PredictiveFlowRequest,
    PredictiveStateRequest,
    RiskEstimationRequest,
    TriggerGateRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/predict", tags=["Predictive Intelligence"])


def _parse_horizons(horizons_str: str) -> list[int]:
    """Parse comma-separated horizon string into list of bounded positive integers."""
    try:
        horizons = [int(h.strip()) for h in horizons_str.split(",") if h.strip()]
        if len(horizons) > 8:
            raise ValueError("At most 8 horizons may be requested at once")
        for h in horizons:
            if h < 1 or h > 16:
                raise ValueError(f"Horizon must be in [1, 16], got {h}")
        return horizons or [1]
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid horizons parameter '{horizons_str}': {exc}",
        ) from exc


def _validate_predict_query_params(asset_criticality: str, action_safety: str, target_ip: Optional[str]) -> tuple[str, str, Optional[str]]:
    crit = asset_criticality.strip().upper()
    if crit not in ("LOW", "MEDIUM", "HIGH", "CRITICAL", "UNKNOWN"):
        raise HTTPException(status_code=400, detail=f"Invalid asset_criticality '{asset_criticality}'")
    safety = action_safety.strip().upper()
    if safety not in ("SAFE", "GUARDED", "RESTRICTED", "UNSAFE", "UNKNOWN"):
        raise HTTPException(status_code=400, detail=f"Invalid action_safety '{action_safety}'")
    tip: Optional[str] = None
    if target_ip is not None and target_ip.strip():
        try:
            tip = validate_ip_or_host(target_ip)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return crit, safety, tip


def _handle_pipeline_exception(exc: Exception) -> HTTPException:
    """Translate domain exceptions into structured HTTPExceptions without leaking internal traces."""
    if isinstance(exc, MissingModelCheckpointError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "MissingModelCheckpoint",
                "message": "Production World Model checkpoint unavailable.",
            },
        )
    elif isinstance(exc, UnsupportedTelemetryFormatError):
        return HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "UnsupportedTelemetryFormat",
                "message": exc.message,
                "details": exc.details,
            },
        )
    elif isinstance(exc, CorruptedTelemetryError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": "CorruptedTelemetry",
                "message": exc.message,
                "details": exc.details,
            },
        )
    elif isinstance(exc, InsufficientTelemetryError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": "InsufficientTelemetry",
                "message": exc.message,
                "details": exc.details,
            },
        )
    elif isinstance(exc, InvalidStateDimensionError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": "InvalidStateDimension",
                "message": exc.message,
                "details": exc.details,
            },
        )
    elif isinstance(exc, ValueError):
        return HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "ValueError", "message": str(exc)},
        )
    else:
        logger.exception("Unexpected error in predictive pipeline: %s", exc)
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "InternalPipelineError", "message": "Internal predictive pipeline failure."},
        )


# ---------------------------------------------------------------------------
# Metadata & Health Endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/model-info",
    summary="Get World Model metadata and checkpoint status",
    response_description="World Model architecture, schema version, weights SHA-256, and supported horizons",
)
async def get_model_info():
    """Retrieve metadata, parameters, and cryptographic fingerprint of the active World Model."""
    try:
        return predictive_service.get_model_info()
    except Exception as exc:
        raise _handle_pipeline_exception(exc) from exc


# ---------------------------------------------------------------------------
# Telemetry File Upload Endpoints (PCAP & CSV)
# ---------------------------------------------------------------------------


@router.post(
    "/pcap",
    summary="Upload PCAP file for end-to-end predictive analysis",
    response_description="Complete 8-stage predictive intelligence report including forecasts and trigger decision",
    responses={
        400: {"model": PredictiveErrorResponse, "description": "Invalid format or empty file"},
        422: {"model": PredictiveErrorResponse, "description": "Corrupted or unparseable packets"},
        503: {"model": PredictiveErrorResponse, "description": "Model checkpoint not found"},
    },
)
async def predict_from_pcap(
    file: UploadFile = File(..., description="PCAP or PCAPNG packet capture file"),
    horizons: str = Query(default="1", description="Comma-separated prediction horizons (e.g. '1' or '1,3,5')"),
    delta_t: float = Query(default=1.0, ge=0.0, description="Base elapsed wall-clock seconds"),
    asset_criticality: str = Query(default="MEDIUM", description="Asset criticality (LOW, MEDIUM, HIGH, CRITICAL)"),
    action_safety: str = Query(default="SAFE", description="Remediation action safety tier (SAFE, RESTRICTED, UNSAFE, UNKNOWN)"),
    target_ip: Optional[str] = Query(default=None, description="Optional target IP address for attribution"),
    top_k: int = Query(default=5, ge=1, le=280, description="Top feature drivers to extract in explainability"),
):
    """Process a raw packet capture (.pcap / .pcapng) through the entire TRINETRA predictive engine."""
    # 1. Format validation
    filename = (file.filename or "").lower()
    valid_exts = (".pcap", ".pcapng", ".cap")
    if not any(filename.endswith(ext) for ext in valid_exts):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "UnsupportedTelemetryFormat",
                "message": f"Expected PCAP file ending with {valid_exts}, got '{file.filename}'",
            },
        )

    # 2. Bounded content & magic-byte validation
    content = await read_bounded_upload(file)
    validate_pcap_magic(content)

    parsed_horizons = _parse_horizons(horizons)
    crit, safety, tip = _validate_predict_query_params(asset_criticality, action_safety, target_ip)

    try:
        result = predictive_service.analyze_pcap(
            pcap_source=content,
            horizons=parsed_horizons,
            delta_t=delta_t,
            asset_criticality=crit,
            action_safety=safety,
            target_ip=tip,
            top_k=top_k,
        )
        return result
    except Exception as exc:
        raise _handle_pipeline_exception(exc) from exc


@router.post(
    "/csv",
    summary="Upload NetFlow / CICFlowMeter CSV for predictive analysis",
    response_description="Complete 8-stage predictive analysis output",
    responses={
        400: {"model": PredictiveErrorResponse, "description": "Invalid format or empty file"},
        422: {"model": PredictiveErrorResponse, "description": "Corrupted or invalid CSV schema"},
        503: {"model": PredictiveErrorResponse, "description": "Model checkpoint not found"},
    },
)
async def predict_from_csv(
    file: UploadFile = File(..., description="CSV file containing flow telemetry"),
    horizons: str = Query(default="1", description="Comma-separated prediction horizons (e.g. '1' or '1,3,5')"),
    delta_t: float = Query(default=1.0, ge=0.0, description="Base elapsed wall-clock seconds"),
    asset_criticality: str = Query(default="MEDIUM", description="Asset criticality (LOW, MEDIUM, HIGH, CRITICAL)"),
    action_safety: str = Query(default="SAFE", description="Remediation action safety tier (SAFE, RESTRICTED, UNSAFE, UNKNOWN)"),
    target_ip: Optional[str] = Query(default=None, description="Optional target IP address"),
    top_k: int = Query(default=5, ge=1, le=280, description="Top feature drivers to extract"),
):
    """Process a flow telemetry CSV file through the TRINETRA predictive engine."""
    filename = (file.filename or "").lower()
    if not filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "UnsupportedTelemetryFormat",
                "message": f"Expected CSV file ending with .csv, got '{file.filename}'",
            },
        )

    content = await read_bounded_upload(file)
    try:
        header_line = content.splitlines()[0].decode("utf-8", errors="strict")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"error": "CorruptedTelemetry", "message": "CSV file is not valid UTF-8 text."},
        ) from exc
    if content.count(b"\n") > MAX_CSV_ROWS:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"CSV exceeds maximum row limit ({MAX_CSV_ROWS}).",
        )
    if header_line.count(",") + 1 > MAX_CSV_COLS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"CSV header exceeds maximum column limit ({MAX_CSV_COLS}).",
        )

    parsed_horizons = _parse_horizons(horizons)
    crit, safety, tip = _validate_predict_query_params(asset_criticality, action_safety, target_ip)

    try:
        result = predictive_service.analyze_csv(
            csv_source=content,
            horizons=parsed_horizons,
            delta_t=delta_t,
            asset_criticality=crit,
            action_safety=safety,
            target_ip=tip,
            top_k=top_k,
        )
        return result
    except Exception as exc:
        raise _handle_pipeline_exception(exc) from exc


# ---------------------------------------------------------------------------
# Direct Vector Endpoints (State & Flow)
# ---------------------------------------------------------------------------


@router.post(
    "/state",
    summary="Direct 280-D Network State vector predictive analysis",
    response_description="Predictive forecast, risk, MITRE stage, explanation, and trigger decision",
    responses={
        422: {"model": PredictiveErrorResponse, "description": "Invalid state dimension or non-finite values"},
        503: {"model": PredictiveErrorResponse, "description": "Model checkpoint not found"},
    },
)
async def predict_from_state(request: PredictiveStateRequest):
    """Execute predictive pipeline directly from a pre-encoded 280-dimensional Network State vector."""
    try:
        result = predictive_service.execute_from_state(
            current_state=request.state_vector,
            horizons=request.horizons or [1],
            delta_t=request.delta_t or 1.0,
            asset_criticality=request.asset_criticality or "MEDIUM",
            action_safety=request.action_safety or "SAFE",
            target_ip=request.target_ip,
            top_k=request.top_k or 5,
        )
        return result
    except Exception as exc:
        raise _handle_pipeline_exception(exc) from exc


@router.post(
    "/flow",
    summary="Single 78-D NetFlow feature vector predictive analysis",
    response_description="Encoded state forecast, risk assessment, explanation, and trigger decision",
    responses={
        422: {"model": PredictiveErrorResponse, "description": "Invalid flow dimensions or non-finite values"},
        503: {"model": PredictiveErrorResponse, "description": "Model checkpoint not found"},
    },
)
async def predict_from_flow(request: PredictiveFlowRequest):
    """Encode a single 78-D canonical flow vector into a Network State and execute predictive analysis."""
    try:
        result = predictive_service.analyze_flow(
            flow_vector=request.flow_features,
            horizons=request.horizons or [1],
            delta_t=request.delta_t or 1.0,
            asset_criticality=request.asset_criticality or "MEDIUM",
            action_safety=request.action_safety or "SAFE",
            target_ip=request.target_ip,
            top_k=request.top_k or 5,
        )
        return result
    except Exception as exc:
        raise _handle_pipeline_exception(exc) from exc


# ---------------------------------------------------------------------------
# Granular Pipeline Step Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/forecast",
    summary="Focused World Model state forecast (S_t -> S_hat_{t+k})",
    response_description="Predicted future state vector and delta vector",
)
async def forecast_step(request: ForecastRequest):
    """Execute raw World Model forecasting without downstream risk or trigger evaluation."""
    try:
        return predictive_service.forecast_only(
            current_state=request.current_state,
            horizon=request.horizon or 1,
            delta_t=request.delta_t or 1.0,
        )
    except Exception as exc:
        raise _handle_pipeline_exception(exc) from exc


@router.post(
    "/risk",
    summary="Focused risk estimation between current and predicted state",
    response_description="Bounded risk score, infiltration indicator, and state drift summary",
)
async def risk_step(request: RiskEstimationRequest):
    """Estimate bounded predictive risk and infiltration heuristic score from two state vectors."""
    try:
        return predictive_service.estimate_risk_only(
            current_state=request.current_state,
            predicted_state=request.predicted_state,
            horizon=request.horizon or 1,
            delta_t=request.delta_t or 1.0,
        )
    except Exception as exc:
        raise _handle_pipeline_exception(exc) from exc


@router.post(
    "/stage",
    summary="Focused attack stage mapping",
    response_description="MITRE ATT&CK progression stage, evidence, and supporting feature groups",
)
async def stage_step(request: AttackStageRequest):
    """Map state trajectory to an observable defensive attack stage."""
    try:
        return predictive_service.map_stage_only(
            current_state=request.current_state,
            predicted_state=request.predicted_state,
            horizon=request.horizon or 1,
            risk_score=request.risk_score,
        )
    except Exception as exc:
        raise _handle_pipeline_exception(exc) from exc


@router.post(
    "/explain",
    summary="Focused State Delta Attribution explainability",
    response_description="Deterministic feature changes, group attributions, and driver text summary",
)
async def explain_step(request: ExplainabilityRequest):
    """Decompose state transition into top driving features and architectural groups."""
    try:
        return predictive_service.explain_only(
            current_state=request.current_state,
            predicted_state=request.predicted_state,
            horizon=request.horizon or 1,
            top_k=request.top_k or 5,
        )
    except Exception as exc:
        raise _handle_pipeline_exception(exc) from exc


@router.post(
    "/trigger",
    summary="Focused Predictive Trigger Gate evaluation and incident handoff",
    response_description="Trigger decision (AUTO_TRIGGER, HUMAN_REVIEW, NO_TRIGGER) and handoff payload",
)
async def trigger_step(request: TriggerGateRequest):
    """Evaluate multi-factor safety gating policy on supplied risk and evidence signals."""
    try:
        decision = predictive_service.trigger_gate.evaluate(
            risk_score=request.risk_score,
            confidence=request.confidence,
            evidence_strength=request.evidence_strength,
            asset_criticality=request.asset_criticality or "MEDIUM",
            action_safety=request.action_safety or "SAFE",
            predicted_stage=request.predicted_stage or "UNKNOWN",
            metadata={"source": "api_trigger_step"},
        )
        handoff = predictive_service.incident_adapter.process_trigger_decision(
            decision=decision,
            target_ip=request.target_ip,
        )
        return {
            "trigger_decision": decision.to_dict(),
            "incident_handoff": handoff.to_dict(),
        }
    except Exception as exc:
        raise _handle_pipeline_exception(exc) from exc

