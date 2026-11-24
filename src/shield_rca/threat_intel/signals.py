"""Threat Intelligence and Multi-Signal Evidence Models for TRINETRA.

Implements the 6 independent security signals:
- Signal A: World Model Predictive Anomaly Signal (Multi-horizon residuals, group attributions)
- Signal B: Sentinel Detection Signal (Rule ID, detector provenance, signature confidence)
- Signal C: Temporal Progression Signal (Persistence, severity escalation, horizon trend)
- Signal D: Network Behaviour Signal (SYN/ACK ratio, fan-out, packet size, connection rate)
- Signal E: Threat Intelligence Signal (Local/offline IOC matches, confidence, TTL check)
- Signal F: Endpoint & Asset Context Signal (Asset criticality, role, maintenance windows)

Strict Invariants:
- Signal A is treated as a predictive anomaly indicator, NOT a calibrated attack probability.
- Missing signals are explicitly reported as UNKNOWN / UNAVAILABLE, never hallucinated.
- Contradictory evidence (e.g., active maintenance window) is explicitly flagged to prevent false alarms.
"""

from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class SignalType(str, Enum):
    """Enumeration of the 6 independent security signals."""

    SIGNAL_A_WORLD_MODEL = "SIGNAL_A_WORLD_MODEL"
    SIGNAL_B_SENTINEL = "SIGNAL_B_SENTINEL"
    SIGNAL_C_TEMPORAL_PROGRESSION = "SIGNAL_C_TEMPORAL_PROGRESSION"
    SIGNAL_D_NETWORK_BEHAVIOUR = "SIGNAL_D_NETWORK_BEHAVIOUR"
    SIGNAL_E_THREAT_INTEL = "SIGNAL_E_THREAT_INTEL"
    SIGNAL_F_ASSET_CONTEXT = "SIGNAL_F_ASSET_CONTEXT"


class SignalStatus(str, Enum):
    """Operational status of a security signal evaluation."""

    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    STALE = "STALE"
    UNKNOWN = "UNKNOWN"


class SeverityLevel(str, Enum):
    """Categorical severity assessment for a signal."""

    NONE = "NONE"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class SignalEvidence:
    """Standardized evidence record produced by each independent signal evaluator."""

    signal_type: SignalType
    status: SignalStatus
    score: float  # Normalized magnitude 0.0 to 1.0 (anomaly strength, not calibrated probability)
    severity: SeverityLevel
    confidence: float  # Reliability of the evaluator 0.0 to 1.0
    is_anomalous: bool
    contradicts_threat: bool  # True if this signal provides benign explanation (e.g. maintenance)
    provenance: str
    timestamp: float
    summary: str
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert evidence record to dictionary representation."""
        res = asdict(self)
        res["signal_type"] = self.signal_type.value
        res["status"] = self.status.value
        res["severity"] = self.severity.value
        return res


# ---------------------------------------------------------------------------
# Signal Adapters & Evaluators
# ---------------------------------------------------------------------------


class WorldModelSignalAdapter:
    """Signal A: Evaluates World Model multi-horizon forecasting residuals.

    Computes residual magnitude across horizons k in {1, 3, 5}, state transition
    deviations, and feature-group attributions. Explicitly maintains that output
    is an uncalibrated residual anomaly score, not an attack probability.
    """

    def __init__(
        self,
        residual_threshold_low: float = 0.20,
        residual_threshold_med: float = 0.35,
        residual_threshold_high: float = 0.50,
        model_name: str = "TemporalContextResidualModel",
    ) -> None:
        self.thresh_low = residual_threshold_low
        self.thresh_med = residual_threshold_med
        self.thresh_high = residual_threshold_high
        self.model_name = model_name

    def evaluate(
        self,
        horizon_residuals: Optional[Dict[int, float]] = None,
        aggregate_residual: Optional[float] = None,
        group_contributions: Optional[Dict[str, float]] = None,
        timestamp: Optional[float] = None,
    ) -> SignalEvidence:
        ts = timestamp or time.time()

        if aggregate_residual is None and horizon_residuals:
            # Weighted average across horizons (favoring multi-step divergence)
            weights = {1: 0.2, 3: 0.3, 5: 0.5}
            total_w = sum(weights.get(k, 0.3) for k in horizon_residuals.keys()) or 1.0
            aggregate_residual = sum(
                res * weights.get(k, 0.3) for k, res in horizon_residuals.items()
            ) / total_w

        if aggregate_residual is None:
            return SignalEvidence(
                signal_type=SignalType.SIGNAL_A_WORLD_MODEL,
                status=SignalStatus.UNAVAILABLE,
                score=0.0,
                severity=SeverityLevel.NONE,
                confidence=0.0,
                is_anomalous=False,
                contradicts_threat=False,
                provenance=self.model_name,
                timestamp=ts,
                summary="World Model forecast residuals unavailable",
                details={},
            )

        # Map aggregate residual into normalized anomaly magnitude [0.0, 1.0]
        score = min(1.0, max(0.0, aggregate_residual / max(1.0, self.thresh_high * 1.5)))

        if aggregate_residual >= self.thresh_high:
            severity = SeverityLevel.HIGH
            is_anom = True
        elif aggregate_residual >= self.thresh_med:
            severity = SeverityLevel.MEDIUM
            is_anom = True
        elif aggregate_residual >= self.thresh_low:
            severity = SeverityLevel.LOW
            is_anom = False
        else:
            severity = SeverityLevel.NONE
            is_anom = False

        # Check horizon escalation (error growing with horizon length)
        escalating = False
        if horizon_residuals and len(horizon_residuals) >= 2:
            sorted_k = sorted(horizon_residuals.keys())
            escalating = horizon_residuals[sorted_k[-1]] > horizon_residuals[sorted_k[0]] * 1.25

        confidence = 0.85 if horizon_residuals and len(horizon_residuals) >= 3 else 0.70

        summary = (
            f"Forecast residual {aggregate_residual:.4f} "
            f"({'Escalating across horizons' if escalating else 'Steady'}); "
            f"Severity={severity.value}"
        )

        return SignalEvidence(
            signal_type=SignalType.SIGNAL_A_WORLD_MODEL,
            status=SignalStatus.AVAILABLE,
            score=round(score, 4),
            severity=severity,
            confidence=round(confidence, 3),
            is_anomalous=is_anom,
            contradicts_threat=False,
            provenance=self.model_name,
            timestamp=ts,
            summary=summary,
            details={
                "aggregate_residual": round(aggregate_residual, 5),
                "horizon_residuals": {k: round(v, 5) for k, v in (horizon_residuals or {}).items()},
                "group_contributions": group_contributions or {},
                "horizon_escalating": escalating,
                "note": "Uncalibrated predictive anomaly indicator (not standalone probability)",
            },
        )


class SentinelSignalAdapter:
    """Signal B: Evaluates Sentinel detection outputs (signatures, rules, baseline detectors)."""

    def __init__(self, default_provenance: str = "Sentinel_SuricataEngine") -> None:
        self.default_provenance = default_provenance

    def evaluate(
        self,
        detected: bool = False,
        rule_id: Optional[str] = None,
        signature_name: Optional[str] = None,
        confidence: float = 0.0,
        provenance: Optional[str] = None,
        detector_scores: Optional[Dict[str, float]] = None,
        timestamp: Optional[float] = None,
    ) -> SignalEvidence:
        ts = timestamp or time.time()
        prov = provenance or self.default_provenance

        if not detected and not rule_id and not detector_scores:
            return SignalEvidence(
                signal_type=SignalType.SIGNAL_B_SENTINEL,
                status=SignalStatus.AVAILABLE,
                score=0.0,
                severity=SeverityLevel.NONE,
                confidence=0.90,
                is_anomalous=False,
                contradicts_threat=False,
                provenance=prov,
                timestamp=ts,
                summary="Sentinel baseline quiescent: zero signatures triggered",
                details={"rule_id": None, "detector_scores": {}},
            )

        conf = min(1.0, max(0.0, confidence))
        if detected:
            if conf >= 0.8:
                sev = SeverityLevel.CRITICAL if "INFILTRATION" in (signature_name or "") or "C2" in (signature_name or "") else SeverityLevel.HIGH
            elif conf >= 0.5:
                sev = SeverityLevel.MEDIUM
            else:
                sev = SeverityLevel.LOW
        else:
            sev = SeverityLevel.NONE

        summary = (
            f"Sentinel match: {signature_name or rule_id or 'Anomaly'}; "
            f"Confidence={conf:.2f}; Severity={sev.value}"
        )

        return SignalEvidence(
            signal_type=SignalType.SIGNAL_B_SENTINEL,
            status=SignalStatus.AVAILABLE,
            score=round(conf, 4),
            severity=sev,
            confidence=round(conf, 3),
            is_anomalous=detected and conf >= 0.5,
            contradicts_threat=False,
            provenance=prov,
            timestamp=ts,
            summary=summary,
            details={
                "rule_id": rule_id,
                "signature_name": signature_name,
                "detector_scores": detector_scores or {},
            },
        )


class TemporalProgressionAdapter:
    """Signal C: Evaluates multi-window temporal progression and severity escalation.

    Maintains sliding state history per entity (e.g. IP) to detect:
    - Persistent anomalous windows (consecutive anomaly count)
    - Positive acceleration / rate of change in residual or risk
    - Sudden regime shift or transition divergence
    """

    def __init__(self, history_window_size: int = 10, persistence_threshold: int = 3) -> None:
        self.window_size = history_window_size
        self.persistence_threshold = persistence_threshold
        self._history: Dict[str, deque] = {}

    def record_and_evaluate(
        self,
        entity_key: str,
        current_score: float,
        is_anomalous: bool,
        timestamp: Optional[float] = None,
    ) -> SignalEvidence:
        ts = timestamp or time.time()
        if entity_key not in self._history:
            self._history[entity_key] = deque(maxlen=self.window_size)

        hist = self._history[entity_key]
        hist.append((ts, current_score, is_anomalous))

        # Calculate metrics over recent sliding window
        window_len = len(hist)
        consecutive_anomalies = 0
        for _, _, anom in reversed(hist):
            if anom:
                consecutive_anomalies += 1
            else:
                break

        # Calculate score trend (acceleration)
        trend = 0.0
        if window_len >= 3:
            recent_avg = sum(s for _, s, _ in list(hist)[-3:]) / 3.0
            older_avg = sum(s for _, s, _ in list(hist)[:3]) / 3.0
            trend = recent_avg - older_avg

        is_persistent = consecutive_anomalies >= self.persistence_threshold
        is_escalating = trend > 0.20

        # Anomaly determination for temporal progression
        temporal_anomalous = is_persistent or (is_anomalous and is_escalating)
        
        # Calculate composite score for Signal C
        progression_score = min(
            1.0,
            (consecutive_anomalies / max(1, self.persistence_threshold)) * 0.6 + max(0.0, trend) * 0.4,
        )

        if progression_score >= 0.75 or consecutive_anomalies >= 4:
            sev = SeverityLevel.HIGH
        elif progression_score >= 0.40 or consecutive_anomalies >= 2:
            sev = SeverityLevel.MEDIUM
        elif progression_score > 0.15:
            sev = SeverityLevel.LOW
        else:
            sev = SeverityLevel.NONE

        summary = (
            f"Temporal progression: {consecutive_anomalies} consecutive anomalous windows; "
            f"Trend={trend:+.3f}; Escalating={is_escalating}"
        )

        return SignalEvidence(
            signal_type=SignalType.SIGNAL_C_TEMPORAL_PROGRESSION,
            status=SignalStatus.AVAILABLE,
            score=round(progression_score, 4),
            severity=sev,
            confidence=0.85 if window_len >= 5 else 0.65,
            is_anomalous=temporal_anomalous,
            contradicts_threat=False,
            provenance="TemporalProgressionEngine",
            timestamp=ts,
            summary=summary,
            details={
                "entity_key": entity_key,
                "history_samples": window_len,
                "consecutive_anomalies": consecutive_anomalies,
                "persistence_threshold": self.persistence_threshold,
                "score_trend": round(trend, 4),
                "is_persistent": is_persistent,
                "is_escalating": is_escalating,
            },
        )

    def reset_entity(self, entity_key: str) -> None:
        """Clear history for an entity upon resolution or session expiration."""
        self._history.pop(entity_key, None)


class NetworkBehaviourAdapter:
    """Signal D: Evaluates empirical network-behavioral metrics.

    Inspects:
    - SYN/ACK imbalance (asymmetric handshake ratio)
    - Connection arrival rates (burst/flood detection)
    - Fan-out (scanning/probing behavior to multiple destinations)
    - Unusual port/protocol profiles
    - Packet size distributional changes
    """

    def __init__(
        self,
        syn_ack_threshold: float = 3.0,
        flow_rate_threshold: float = 50.0,
        fan_out_threshold: int = 15,
    ) -> None:
        self.syn_ack_thresh = syn_ack_threshold
        self.flow_rate_thresh = flow_rate_threshold
        self.fan_out_thresh = fan_out_threshold

    def evaluate(
        self,
        syn_ack_ratio: Optional[float] = None,
        flows_per_sec: Optional[float] = None,
        distinct_dst_ips: Optional[int] = None,
        unusual_port_detected: bool = False,
        packet_size_mean: Optional[float] = None,
        flow_duration_mean: Optional[float] = None,
        timestamp: Optional[float] = None,
    ) -> SignalEvidence:
        ts = timestamp or time.time()

        anomalies_detected = []
        sub_scores = []

        # 1. Check SYN/ACK ratio
        if syn_ack_ratio is not None:
            if syn_ack_ratio >= self.syn_ack_thresh * 2:
                anomalies_detected.append(f"Severe SYN/ACK imbalance ({syn_ack_ratio:.2f})")
                sub_scores.append(1.0)
            elif syn_ack_ratio >= self.syn_ack_thresh:
                anomalies_detected.append(f"Elevated SYN/ACK ratio ({syn_ack_ratio:.2f})")
                sub_scores.append(0.65)
            else:
                sub_scores.append(0.0)

        # 2. Check Flow / Connection Rate
        if flows_per_sec is not None:
            if flows_per_sec >= self.flow_rate_thresh * 2:
                anomalies_detected.append(f"High flow surge ({flows_per_sec:.1f} flows/s)")
                sub_scores.append(0.9)
            elif flows_per_sec >= self.flow_rate_thresh:
                anomalies_detected.append(f"Elevated flow rate ({flows_per_sec:.1f} flows/s)")
                sub_scores.append(0.5)
            else:
                sub_scores.append(0.0)

        # 3. Check Fan-Out
        if distinct_dst_ips is not None:
            if distinct_dst_ips >= self.fan_out_thresh * 2:
                anomalies_detected.append(f"Massive fan-out probe ({distinct_dst_ips} dst IPs)")
                sub_scores.append(0.95)
            elif distinct_dst_ips >= self.fan_out_thresh:
                anomalies_detected.append(f"Suspicious fan-out ({distinct_dst_ips} dst IPs)")
                sub_scores.append(0.6)
            else:
                sub_scores.append(0.0)

        # 4. Unusual Port
        if unusual_port_detected:
            anomalies_detected.append("Unusual destination port activity")
            sub_scores.append(0.55)

        if not sub_scores:
            return SignalEvidence(
                signal_type=SignalType.SIGNAL_D_NETWORK_BEHAVIOUR,
                status=SignalStatus.UNAVAILABLE,
                score=0.0,
                severity=SeverityLevel.NONE,
                confidence=0.0,
                is_anomalous=False,
                contradicts_threat=False,
                provenance="NetworkBehaviourMonitor",
                timestamp=ts,
                summary="Network behavioral telemetry metrics unavailable",
                details={},
            )

        composite_score = min(1.0, sum(sub_scores) / max(1, len(sub_scores)) + (0.2 * len(anomalies_detected)))
        is_anom = len(anomalies_detected) > 0 and composite_score >= 0.45

        if composite_score >= 0.75:
            sev = SeverityLevel.HIGH
        elif composite_score >= 0.45:
            sev = SeverityLevel.MEDIUM
        elif composite_score > 0.15:
            sev = SeverityLevel.LOW
        else:
            sev = SeverityLevel.NONE

        summary = (
            f"Network behavior: {len(anomalies_detected)} deviations; "
            f"{'; '.join(anomalies_detected) if anomalies_detected else 'Normal traffic profile'}"
        )

        return SignalEvidence(
            signal_type=SignalType.SIGNAL_D_NETWORK_BEHAVIOUR,
            status=SignalStatus.AVAILABLE,
            score=round(composite_score, 4),
            severity=sev,
            confidence=0.85,
            is_anomalous=is_anom,
            contradicts_threat=False,
            provenance="NetworkBehaviourMonitor",
            timestamp=ts,
            summary=summary,
            details={
                "syn_ack_ratio": syn_ack_ratio,
                "flows_per_sec": flows_per_sec,
                "distinct_dst_ips": distinct_dst_ips,
                "unusual_port_detected": unusual_port_detected,
                "packet_size_mean": packet_size_mean,
                "flow_duration_mean": flow_duration_mean,
                "detected_deviations": anomalies_detected,
            },
        )

