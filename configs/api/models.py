from pydantic import BaseModel, Field, field_validator
from typing import Any, List, Literal, Optional
from datetime import datetime
import math

from api.security import validate_bpf_filter, validate_ip_or_host
from shield_rca.world_model.trigger_gate import normalize_attack_stage_name

ALLOWED_ASSET_CRITICALITIES: tuple[str, ...] = ("LOW", "MEDIUM", "HIGH", "CRITICAL", "UNKNOWN")
ALLOWED_ACTION_SAFETIES: tuple[str, ...] = ("SAFE", "GUARDED", "RESTRICTED", "UNSAFE", "UNKNOWN")


def _validate_finite_vector(v: List[float], expected_len: int, field_name: str) -> List[float]:
    if len(v) != expected_len:
        raise ValueError(f"{field_name} must have exactly {expected_len} elements, got {len(v)}")
    for val in v:
        if not math.isfinite(float(val)):
            raise ValueError(f"{field_name} contains non-finite value (NaN or Inf)")
    return v


def _validate_horizons_list(v: Optional[List[int]]) -> Optional[List[int]]:
    if v is None:
        return [1]
    if not v or len(v) > 8:
        raise ValueError("horizons must contain between 1 and 8 steps")
    cleaned: List[int] = []
    for h in v:
        if int(h) < 1 or int(h) > 16:
            raise ValueError(f"Horizon step k must be in [1, 16], got {h}")
        cleaned.append(int(h))
    return cleaned


def _normalize_enum_str(v: Optional[str], allowed: tuple[str, ...], default: str, name: str) -> str:
    norm = str(v or default).strip().upper()
    if norm not in allowed:
        raise ValueError(f"{name} must be one of {allowed}, got '{v}'")
    return norm

class IncidentResponse(BaseModel):
    id: str
    title: str
    severity: str
    status: str
    created_at: datetime

class AnomalyResponse(BaseModel):
    id: str
    incident_id: str
    source: str
    metric: str
    value: float
    timestamp: datetime

class RootCauseResponse(BaseModel):
    id: str
    incident_id: str
    service: str
    description: str
    created_at: datetime

class ActionResponse(BaseModel):
    id: str
    incident_id: str
    action_type: str
    target: str
    status: str
    executed_at: Optional[datetime] = None

class LogResponse(BaseModel):
    id: str
    incident_id: str
    message: str
    agent: str
    timestamp: datetime

class IncidentDetailsResponse(BaseModel):
    incident: IncidentResponse
    anomalies: List[AnomalyResponse]
    root_causes: List[RootCauseResponse]
    actions: List[ActionResponse]
    logs: List[LogResponse]

class RunPipelineResponse(BaseModel):
    message: str
    incident_id: str


# ===========================================================================
# Predictive Intelligence Models (Phase 1)
# ===========================================================================

class PredictiveStateRequest(BaseModel):
    state_vector: List[float] = Field(..., description="280-dimensional Network State vector S_t")
    horizons: Optional[List[int]] = Field(default=[1], description="Prediction horizons k (e.g. [1, 3, 5])")
    delta_t: Optional[float] = Field(default=1.0, ge=0.0, le=86400.0, description="Base elapsed wall-clock time in seconds")
    asset_criticality: Optional[str] = Field(default="MEDIUM", description="Target asset criticality (LOW, MEDIUM, HIGH, CRITICAL)")
    action_safety: Optional[str] = Field(default="SAFE", description="Safety tier of prospective actions (SAFE, RESTRICTED, UNSAFE, UNKNOWN)")
    target_ip: Optional[str] = Field(default=None, max_length=253, description="Optional target IP address for threat attribution")
    top_k: Optional[int] = Field(default=5, ge=1, le=280, description="Number of top feature drivers in explainability")

    @field_validator("state_vector")
    @classmethod
    def validate_state_vector(cls, v: List[float]) -> List[float]:
        return _validate_finite_vector(v, 280, "state_vector")

    @field_validator("horizons")
    @classmethod
    def validate_horizons(cls, v: Optional[List[int]]) -> Optional[List[int]]:
        return _validate_horizons_list(v)

    @field_validator("delta_t")
    @classmethod
    def validate_dt(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not math.isfinite(float(v)):
            raise ValueError("delta_t must be finite")
        return v

    @field_validator("asset_criticality")
    @classmethod
    def validate_crit(cls, v: Optional[str]) -> str:
        return _normalize_enum_str(v, ALLOWED_ASSET_CRITICALITIES, "MEDIUM", "asset_criticality")

    @field_validator("action_safety")
    @classmethod
    def validate_safety(cls, v: Optional[str]) -> str:
        return _normalize_enum_str(v, ALLOWED_ACTION_SAFETIES, "SAFE", "action_safety")

    @field_validator("target_ip")
    @classmethod
    def validate_tip(cls, v: Optional[str]) -> Optional[str]:
        return validate_ip_or_host(v) if v is not None and v.strip() else None


class PredictiveFlowRequest(BaseModel):
    flow_features: List[float] = Field(..., description="78-dimensional canonical NetFlow feature vector")
    horizons: Optional[List[int]] = Field(default=[1], description="Prediction horizons k (e.g. [1, 3, 5])")
    delta_t: Optional[float] = Field(default=1.0, ge=0.0, le=86400.0, description="Base elapsed wall-clock time in seconds")
    asset_criticality: Optional[str] = Field(default="MEDIUM", description="Target asset criticality (LOW, MEDIUM, HIGH, CRITICAL)")
    action_safety: Optional[str] = Field(default="SAFE", description="Safety tier of prospective actions (SAFE, GUARDED, RESTRICTED, UNSAFE, UNKNOWN)")
    target_ip: Optional[str] = Field(default=None, max_length=253, description="Optional target IP address")
    top_k: Optional[int] = Field(default=5, ge=1, le=280, description="Number of top feature drivers in explainability")

    @field_validator("flow_features")
    @classmethod
    def validate_flow_features(cls, v: List[float]) -> List[float]:
        return _validate_finite_vector(v, 78, "flow_features")

    @field_validator("horizons")
    @classmethod
    def validate_horizons(cls, v: Optional[List[int]]) -> Optional[List[int]]:
        return _validate_horizons_list(v)

    @field_validator("asset_criticality")
    @classmethod
    def validate_crit(cls, v: Optional[str]) -> str:
        return _normalize_enum_str(v, ALLOWED_ASSET_CRITICALITIES, "MEDIUM", "asset_criticality")

    @field_validator("action_safety")
    @classmethod
    def validate_safety(cls, v: Optional[str]) -> str:
        return _normalize_enum_str(v, ALLOWED_ACTION_SAFETIES, "SAFE", "action_safety")

    @field_validator("target_ip")
    @classmethod
    def validate_tip(cls, v: Optional[str]) -> Optional[str]:
        return validate_ip_or_host(v) if v is not None and v.strip() else None


class ForecastRequest(BaseModel):
    current_state: List[float] = Field(..., description="Current 280-d Network State vector S_t")
    horizon: Optional[int] = Field(default=1, ge=1, le=16, description="Forecast step horizon k")
    delta_t: Optional[float] = Field(default=1.0, ge=0.0, le=86400.0, description="Elapsed wall-clock time in seconds")

    @field_validator("current_state")
    @classmethod
    def validate_current_state(cls, v: List[float]) -> List[float]:
        return _validate_finite_vector(v, 280, "current_state")


class RiskEstimationRequest(BaseModel):
    current_state: List[float] = Field(..., description="Current 280-d Network State vector S_t")
    predicted_state: List[float] = Field(..., description="Predicted 280-d Network State vector S_hat_{t+k}")
    horizon: Optional[int] = Field(default=1, ge=1, le=16, description="Horizon step k")
    delta_t: Optional[float] = Field(default=1.0, ge=0.0, le=86400.0, description="Elapsed wall-clock time in seconds")

    @field_validator("current_state", "predicted_state")
    @classmethod
    def validate_states(cls, v: List[float]) -> List[float]:
        return _validate_finite_vector(v, 280, "state_vector")


class AttackStageRequest(BaseModel):
    current_state: List[float] = Field(..., description="Current 280-d Network State vector S_t")
    predicted_state: List[float] = Field(..., description="Predicted 280-d Network State vector S_hat_{t+k}")
    horizon: Optional[int] = Field(default=1, ge=1, le=16, description="Horizon step k")
    risk_score: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Optional computed risk score in [0.0, 1.0]")

    @field_validator("current_state", "predicted_state")
    @classmethod
    def validate_states(cls, v: List[float]) -> List[float]:
        return _validate_finite_vector(v, 280, "state_vector")


class ExplainabilityRequest(BaseModel):
    current_state: List[float] = Field(..., description="Current 280-d Network State vector S_t")
    predicted_state: List[float] = Field(..., description="Predicted 280-d Network State vector S_hat_{t+k}")
    horizon: Optional[int] = Field(default=1, ge=1, le=16, description="Horizon step k")
    top_k: Optional[int] = Field(default=5, ge=1, le=280, description="Number of top drivers to extract")

    @field_validator("current_state", "predicted_state")
    @classmethod
    def validate_states(cls, v: List[float]) -> List[float]:
        return _validate_finite_vector(v, 280, "state_vector")


class TriggerGateRequest(BaseModel):
    risk_score: float = Field(..., ge=0.0, le=1.0, description="Predictive risk score in [0.0, 1.0]")
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Genuine model confidence proxy or None")
    evidence_strength: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Supporting telemetry evidence strength")
    asset_criticality: Optional[str] = Field(default="MEDIUM", description="Asset criticality (LOW, MEDIUM, HIGH, CRITICAL)")
    action_safety: Optional[str] = Field(default="SAFE", description="Remediation action safety (SAFE, GUARDED, RESTRICTED, UNSAFE, UNKNOWN)")
    predicted_stage: Optional[str] = Field(default="UNKNOWN", max_length=64, description="Predicted MITRE stage category")
    target_ip: Optional[str] = Field(default=None, max_length=253, description="Optional target IP address")

    @field_validator("asset_criticality")
    @classmethod
    def validate_crit(cls, v: Optional[str]) -> str:
        return _normalize_enum_str(v, ALLOWED_ASSET_CRITICALITIES, "MEDIUM", "asset_criticality")

    @field_validator("action_safety")
    @classmethod
    def validate_safety(cls, v: Optional[str]) -> str:
        return _normalize_enum_str(v, ALLOWED_ACTION_SAFETIES, "SAFE", "action_safety")

    @field_validator("predicted_stage")
    @classmethod
    def validate_stage(cls, v: Optional[str]) -> str:
        return normalize_attack_stage_name(v or "UNKNOWN").value

    @field_validator("target_ip")
    @classmethod
    def validate_tip(cls, v: Optional[str]) -> Optional[str]:
        return validate_ip_or_host(v) if v is not None and v.strip() else None


class PredictiveErrorResponse(BaseModel):
    error: str = Field(..., description="High-level error classification")
    detail: str = Field(..., description="Detailed description of the validation or processing failure")
    error_code: str = Field(..., description="Machine-readable error code")
    details: Optional[dict] = Field(default=None, description="Structured failure context")


# ===========================================================================
# Live Monitoring & Streaming Models (Phase 2)
# ===========================================================================

class MonitorStartRequest(BaseModel):
    mode: Optional[str] = Field(default="LIVE_INTERFACE", max_length=32, description="Capture mode: 'LIVE_INTERFACE' or 'PCAP_REPLAY'")
    interface: Optional[str] = Field(default=None, max_length=256, description="Name or description of network interface for LIVE_INTERFACE mode")
    pcap_path: Optional[str] = Field(default=None, max_length=512, description="Local path to .pcap file for PCAP_REPLAY mode")
    bpf_filter: Optional[str] = Field(default="ip", max_length=256, description="BPF filter expression (e.g. 'ip', 'tcp port 80')")
    window_size: Optional[int] = Field(default=20, ge=1, le=1000, description="Temporal window size T in number of flow observations")
    stride: Optional[int] = Field(default=1, ge=1, le=100, description="Window slide stride in flow observations")
    idle_timeout_s: Optional[float] = Field(default=30.0, ge=1.0, le=3600.0, description="Flow inactivity timeout in seconds")
    active_timeout_s: Optional[float] = Field(default=120.0, ge=1.0, le=7200.0, description="Maximum flow active duration before flush")
    max_active_flows: Optional[int] = Field(default=10000, ge=100, le=100000, description="Maximum active flow table capacity")
    horizons: Optional[List[int]] = Field(default=[1, 3, 5], description="Forecast horizons k")
    asset_criticality: Optional[str] = Field(default="MEDIUM", description="Asset criticality (LOW, MEDIUM, HIGH, CRITICAL)")
    action_safety: Optional[str] = Field(default="SAFE", description="Prospective action safety (SAFE, RESTRICTED, UNSAFE, UNKNOWN)")
    target_ip: Optional[str] = Field(default=None, max_length=253, description="Optional target IP address for threat attribution")
    top_k: Optional[int] = Field(default=5, ge=1, le=280, description="Number of top feature attributions")
    replay_speed: Optional[float] = Field(default=0.0, ge=0.0, le=1000.0, description="Replay multiplier for PCAP replay (0.0 = max throughput)")
    max_packets: Optional[int] = Field(default=None, ge=1, le=5000000, description="Optional upper limit on captured packets")

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        norm = v.strip().upper()
        if norm not in ("LIVE_INTERFACE", "PCAP_REPLAY"):
            raise ValueError("mode must be 'LIVE_INTERFACE' or 'PCAP_REPLAY'")
        return norm

    @field_validator("bpf_filter")
    @classmethod
    def validate_bpf(cls, v: Optional[str]) -> Optional[str]:
        return validate_bpf_filter(v) if v is not None else "ip"

    @field_validator("horizons")
    @classmethod
    def validate_horizons(cls, v: Optional[List[int]]) -> Optional[List[int]]:
        return _validate_horizons_list(v) if v is not None else [1, 3, 5]

    @field_validator("asset_criticality")
    @classmethod
    def validate_crit(cls, v: Optional[str]) -> str:
        return _normalize_enum_str(v, ALLOWED_ASSET_CRITICALITIES, "MEDIUM", "asset_criticality")

    @field_validator("action_safety")
    @classmethod
    def validate_safety(cls, v: Optional[str]) -> str:
        return _normalize_enum_str(v, ALLOWED_ACTION_SAFETIES, "SAFE", "action_safety")


class MonitorStatusResponse(BaseModel):
    status: str
    session_id: Optional[str] = None
    mode: Optional[str] = None
    interface: Optional[str] = None
    pcap_path: Optional[str] = None
    bpf_filter: Optional[str] = None
    window_size: int = 20
    stride: int = 1
    horizons: List[int] = [1, 3, 5]
    start_time: Optional[float] = None
    stop_time: Optional[float] = None
    authorized_expires_at: Optional[float] = None
    live_shadow_authorized: bool = False
    total_packets_received: int = 0
    packet_drops: int = 0
    capture_errors: int = 0
    degraded_reason: Optional[str] = None
    active_flows: int = 0
    completed_flows: int = 0
    bytes_observed: int = 0
    direction_counts: dict = {}
    flow_latency_p50_ms: Optional[float] = None
    flow_latency_p95_ms: Optional[float] = None
    windows_processed: int = 0
    predictions_generated: int = 0
    adapter_stats: dict = {}
    adapter_completed: bool = False
    safe_mode: bool = True


class MonitorHealthResponse(BaseModel):
    status: str
    is_healthy: bool
    memory_rss_bytes: int
    memory_rss_mb: float
    cpu_percent: float
    ram_available_gb: Optional[float] = None
    disk_free_gb: Optional[float] = None
    packet_queue_size: int
    packet_queue_capacity: int
    packet_queue_usage_pct: float
    packet_drops: int
    capture_errors: int = 0
    active_ws_clients: int


class FlowStatsResponse(BaseModel):
    active_flows: int = 0
    total_flows_completed: int = 0
    total_packets_processed: int = 0
    bytes_observed: int = 0
    duplicate_packets: int = 0
    disordered_packets: int = 0
    idle_evictions: int = 0
    forced_evictions: int = 0
    tcp_flows: int = 0
    udp_flows: int = 0
    icmp_flows: int = 0
    other_flows: int = 0
    ipv4_flows: int = 0
    ipv6_flows: int = 0


# ===========================================================================
# Incident Response & Human-in-the-Loop Approval Models (Phase 3)
# ===========================================================================

class CreateIncidentRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=256, description="Incident title or description")
    severity: Optional[str] = Field(default="HIGH", description="Severity (LOW, MEDIUM, HIGH, CRITICAL)")
    incident_type: Optional[str] = Field(default="PREDICTIVE", description="Incident origin: PREDICTIVE or REACTIVE")
    target_ip: Optional[str] = Field(default=None, max_length=253, description="Target host or IP address")
    risk_score: Optional[float] = Field(default=0.0, ge=0.0, le=1.0, description="Predictive risk score")
    predicted_stage: Optional[str] = Field(default="NORMAL", max_length=64, description="Predicted MITRE ATT&CK stage")
    trigger_decision: Optional[str] = Field(default="HUMAN_REVIEW", max_length=32, description="Trigger decision outcome")

    @field_validator("severity")
    @classmethod
    def validate_sev(cls, v: Optional[str]) -> str:
        return _normalize_enum_str(v, ("LOW", "MEDIUM", "HIGH", "CRITICAL"), "HIGH", "severity")

    @field_validator("target_ip")
    @classmethod
    def validate_tip(cls, v: Optional[str]) -> Optional[str]:
        return validate_ip_or_host(v) if v is not None and v.strip() else None


class ApprovalDecisionRequest(BaseModel):
    operator_id: str = Field(..., min_length=1, max_length=128, description="Identity or badge of authorizing SOC operator")
    submitted_plan_hash: Optional[str] = Field(default=None, max_length=128, description="SHA-256 fingerprint of the approved plan version")
    note: Optional[str] = Field(default=None, max_length=1000, description="Optional authorization commentary or ticket ID")


class ApprovalRejectionRequest(BaseModel):
    operator_id: str = Field(..., min_length=1, max_length=128, description="Identity of rejecting SOC operator")
    reason: str = Field(..., min_length=1, max_length=512, description="Mandatory justification for rejecting proposed remediation")


class ApprovalItemResponse(BaseModel):
    id: str
    incident_id: str
    plan_hash: str
    plan_version: int = 1
    proposed_actions: List[dict] = []
    rollback_plan: List[dict] = []
    risk_score: float = 0.0
    predicted_stage: str = "NORMAL"
    target_ip: str = ""
    guardian_assessment: dict = {}
    reasons: List[str] = []
    blocking_reasons: List[str] = []
    created_at: float
    expires_at: float
    status: str
    is_expired: bool = False
    decided_by: Optional[str] = None
    decided_at: Optional[float] = None
    decision_reason: Optional[str] = None


# ===========================================================================
# Threat Intelligence & Multi-Signal Correlation Models (Phase 3.0)
# ===========================================================================

class CorrelationEventRequest(BaseModel):
    target_ip: str = Field(..., description="Target endpoint IP address")
    target_port: Optional[int] = Field(default=None, description="Target destination port")
    protocol: Optional[str] = Field(default="TCP", description="Network protocol")
    # Signal A inputs
    horizon_residuals: Optional[dict[int, float]] = Field(default=None, description="Residuals across horizons k=1,3,5")
    aggregate_residual: Optional[float] = Field(default=None, description="Aggregate forecasting residual")
    group_contributions: Optional[dict[str, float]] = Field(default=None, description="Attribution per feature group")
    # Signal B inputs
    sentinel_detected: bool = Field(default=False, description="Whether Sentinel signatures matched")
    sentinel_rule_id: Optional[str] = Field(default=None, description="Matched rule ID")
    sentinel_signature: Optional[str] = Field(default=None, description="Signature name")
    sentinel_confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Sentinel confidence score")
    detector_scores: Optional[dict[str, float]] = Field(default=None, description="Sub-detector score breakdown")
    # Signal D inputs
    syn_ack_ratio: Optional[float] = Field(default=None, description="SYN to ACK packet ratio")
    flows_per_sec: Optional[float] = Field(default=None, description="Observed flow rate")
    distinct_dst_ips: Optional[int] = Field(default=None, description="Fan-out destination IP count")
    unusual_port_detected: bool = Field(default=False, description="Unusual or non-allowlisted port access")
    # Signal E & F observables
    observable: Optional[str] = Field(default=None, description="Observable value (IP, domain, hash)")
    metadata: Optional[dict] = Field(default=None, description="Auxiliary event metadata")


class CorrelationAnalyzeRequest(BaseModel):
    target_ip: str = Field(..., description="Target endpoint IP address")
    target_port: Optional[int] = Field(default=None, description="Target destination port")
    observable: Optional[str] = Field(default=None, description="Observable value for threat intelligence check")


class ThreatAssessmentResponse(BaseModel):
    case_id: str
    target_ip: str
    target_port: Optional[int] = None
    category: str
    confidence: float
    composite_threat_score: float
    signals: dict = {}
    corroborating_signals: List[str] = []
    contradicting_signals: List[str] = []
    missing_signals: List[str] = []
    explanation: str
    detailed_reasons: List[str] = []
    recommended_action: str
    created_at: float


class ThreatCaseResponse(BaseModel):
    case_id: str
    target_ip: str
    target_port: Optional[int] = None
    protocol: Optional[str] = None
    first_seen: float
    last_updated: float
    event_count: int
    status: str
    latest_assessment: Optional[ThreatAssessmentResponse] = None
    recent_events_count: int = 0


class ThreatSignalRegistryItem(BaseModel):
    id: str
    name: str
    signal_type: str
    description: str
    status: str
    properties: List[str] = []


class CorrelationHealthResponse(BaseModel):
    status: str
    engine_active: bool
    correlation_window_seconds: float
    total_cases: int
    total_indicators: int
    total_assets: int
    safe_mode: bool


# ===========================================================================
# Phase 4.2 CyberHeal, Verification, Rollback, RLM & NetFlow Models
# ===========================================================================

class CorrelateIncidentRequest(BaseModel):
    incident_id: Optional[str] = Field(default=None, max_length=64, description="Optional caller incident ID")
    source: str = Field(default="SOC_CORRELATION", max_length=128, description="Alert source identifier")
    title: str = Field(..., min_length=1, max_length=256, description="Incident title")
    target_ip: str = Field(..., min_length=1, max_length=253, description="Target host IP")
    severity: str = Field(default="HIGH", description="LOW, MEDIUM, HIGH, CRITICAL")
    incident_type: str = Field(default="PREDICTIVE", max_length=32, description="REACTIVE or PREDICTIVE")
    attack_stage: str = Field(default="INFILTRATION", max_length=64, description="Observed/predicted attack stage")
    confidence_score: float = Field(default=0.85, ge=0.0, le=1.0)
    trajectory_risk_score: float = Field(default=0.82, ge=0.0, le=1.0)
    asset_criticality: str = Field(default="MEDIUM")
    action_safety: str = Field(default="UNKNOWN")
    preferred_action: Optional[str] = Field(default=None, max_length=64)
    trigger_decision: Optional[str] = Field(default="HUMAN_REVIEW", max_length=32)
    replay_session_id: Optional[str] = Field(default=None, max_length=128)
    simulate_execution_failure: bool = Field(default=False)
    historical_replay_mode: bool = Field(default=True)
    before_metrics: Optional[dict[str, float]] = Field(default=None)
    after_metrics: Optional[dict[str, float]] = Field(default=None)
    predictive_reasons: List[str] = Field(default_factory=list, max_length=100)
    anomalies: List[dict] = Field(default_factory=list, max_length=200)
    evidence_tier: str = Field(default="VERIFIED_SECURITY_INCIDENT", max_length=48)
    is_experimental_model: bool = Field(default=False)
    ood_detected: bool = Field(default=False)
    abstention_status: bool = Field(default=False)
    domain_compatibility: Optional[str] = Field(default=None, max_length=48)
    target_scope: Optional[str] = Field(default=None, max_length=128)
    raw_command_override: Optional[str] = Field(default=None, max_length=256)
    agent_timeout_s: float = Field(default=15.0, ge=0.01, le=120.0)
    execution_mode: str = Field(default="SIMULATION", max_length=24)
    lab_env_id: Optional[str] = Field(default=None, max_length=64)
    authorized_target_id: Optional[str] = Field(default=None, max_length=64)
    verification_criteria: Optional[dict[str, Any]] = Field(default=None)

    @field_validator("target_ip")
    @classmethod
    def validate_tip(cls, v: str) -> str:
        return validate_ip_or_host(v)

    @field_validator("severity")
    @classmethod
    def validate_sev(cls, v: str) -> str:
        return _normalize_enum_str(v, ("LOW", "MEDIUM", "HIGH", "CRITICAL"), "HIGH", "severity")

    @field_validator("asset_criticality")
    @classmethod
    def validate_crit(cls, v: str) -> str:
        return _normalize_enum_str(v, ("LOW", "MEDIUM", "HIGH", "CRITICAL", "UNKNOWN"), "MEDIUM", "asset_criticality")

    @field_validator("action_safety")
    @classmethod
    def validate_safety(cls, v: str) -> str:
        return _normalize_enum_str(v, ("SAFE", "GUARDED", "RESTRICTED", "UNSAFE", "UNKNOWN"), "UNKNOWN", "action_safety")

    @field_validator("before_metrics", "after_metrics")
    @classmethod
    def validate_metrics_finite(cls, v: Optional[dict[str, float]]) -> Optional[dict[str, float]]:
        if v is None:
            return None
        for k, val in v.items():
            if not math.isfinite(float(val)):
                raise ValueError(f"Metric '{k}' contains non-finite float value")
        return v


class RollbackSimulationRequest(BaseModel):
    operator_id: str = Field(..., min_length=1, max_length=128, description="Operator authorizing simulated rollback")
    reason: str = Field(default="Operator or verification-triggered rollback", min_length=1, max_length=512)
    simulate_rollback_failure: bool = Field(default=False)


class RLMReviewRequest(BaseModel):
    operator_id: str = Field(..., min_length=1, max_length=128, description="Reviewer identity")
    review_status: Literal["PENDING_REVIEW", "ACCEPTED_FOR_RESEARCH", "REJECTED", "INSUFFICIENT_EVIDENCE"] = Field(
        ..., description="PENDING_REVIEW, ACCEPTED_FOR_RESEARCH, REJECTED, INSUFFICIENT_EVIDENCE"
    )
    notes: Optional[str] = Field(default=None, max_length=1000)


class RecommendationDecisionRequest(BaseModel):
    operator_id: str = Field(..., min_length=1, max_length=128, description="Reviewer operator identity")
    decision: Literal["APPROVED", "REJECTED", "WITHDRAWN", "SUPERSEDED", "PENDING_REVIEW"] = Field(...)
    reason: str = Field(default="", max_length=512)
    reviewer_role: str = Field(default="operator", max_length=32)


class NetFlowAnalyzeRequest(BaseModel):
    source_path: str = Field(..., min_length=1, max_length=512, description="Authorized local .binetflow, .csv, or .zip archive path")
    zip_member: Optional[str] = Field(default=None, max_length=256, description="Optional archive member when source_path is a zip")
    max_rows: int = Field(default=5000, ge=50, le=50000)
    correlate_hosts: bool = Field(default=True)
    route_to_cyberheal: bool = Field(default=False)





