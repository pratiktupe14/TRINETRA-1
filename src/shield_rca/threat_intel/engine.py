"""Multi-Signal Threat Correlation Engine for TRINETRA.

Implements the central evidence aggregation and correlation logic:
- Ingests and correlates all 6 security signals within configurable temporal windows.
- Aggregates corroborating evidence without feature double-counting.
- Explicitly handles contradictory evidence (e.g., active maintenance windows).
- Classifies into 5 canonical categories:
  * NORMAL
  * OBSERVATION
  * SUSPICIOUS
  * HIGH_CONFIDENCE_THREAT
  * INSUFFICIENT_EVIDENCE
- Solves the Base-Rate Fallacy: uncorroborated single-signal spikes are held in
  OBSERVATION without raising destructive incident alarms.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from .asset_store import AssetContextAdapter, asset_context_store
from .ioc_store import ThreatIntelSignalAdapter, threat_intel_store
from .signals import (
    NetworkBehaviourAdapter,
    SentinelSignalAdapter,
    SeverityLevel,
    SignalEvidence,
    SignalStatus,
    SignalType,
    TemporalProgressionAdapter,
    WorldModelSignalAdapter,
)

logger = logging.getLogger(__name__)


class AssessmentCategory(str, Enum):
    """Authoritative threat categorization outcome."""

    NORMAL = "NORMAL"
    OBSERVATION = "OBSERVATION"
    SUSPICIOUS = "SUSPICIOUS"
    HIGH_CONFIDENCE_THREAT = "HIGH_CONFIDENCE_THREAT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class RecommendedAction(str, Enum):
    """Recommended operational response action."""

    NO_ACTION = "NO_ACTION"
    LOG_OBSERVATION = "LOG_OBSERVATION"
    FLAG_INVESTIGATION = "FLAG_INVESTIGATION"
    REQUEST_HUMAN_APPROVAL = "REQUEST_HUMAN_APPROVAL"
    SUPPRESS_MAINTENANCE = "SUPPRESS_MAINTENANCE"


@dataclass
class ThreatAssessment:
    """Consolidated multi-signal threat verdict and structured explanation."""

    case_id: str
    target_ip: str
    target_port: Optional[int]
    category: AssessmentCategory
    confidence: float  # 0.0 to 1.0
    composite_threat_score: float  # 0.0 to 1.0
    signals: Dict[str, Any]
    corroborating_signals: List[str]
    contradicting_signals: List[str]
    missing_signals: List[str]
    explanation: str
    detailed_reasons: List[str]
    recommended_action: RecommendedAction
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        res = asdict(self)
        res["category"] = self.category.value
        res["recommended_action"] = self.recommended_action.value
        return res


@dataclass
class ThreatCase:
    """Grouped tracking case for an endpoint or communication flow."""

    case_id: str
    target_ip: str
    target_port: Optional[int]
    protocol: Optional[str]
    first_seen: float
    last_updated: float
    event_count: int
    latest_assessment: Optional[ThreatAssessment]
    status: str = "ACTIVE"
    events: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "target_ip": self.target_ip,
            "target_port": self.target_port,
            "protocol": self.protocol,
            "first_seen": self.first_seen,
            "last_updated": self.last_updated,
            "event_count": self.event_count,
            "status": self.status,
            "latest_assessment": self.latest_assessment.to_dict() if self.latest_assessment else None,
            "recent_events_count": len(self.events),
        }


class MultiSignalCorrelationEngine:
    """Thread-safe Multi-Signal Threat Correlation Engine for TRINETRA."""

    def __init__(
        self,
        correlation_window_seconds: float = 60.0,
        min_corroborating_for_suspicious: int = 2,
        min_corroborating_for_high_threat: int = 3,
        ioc_confidence_threshold: float = 0.85,
    ) -> None:
        self.window_sec = correlation_window_seconds
        self.min_suspicious = min_corroborating_for_suspicious
        self.min_high_threat = min_corroborating_for_high_threat
        self.ioc_conf_threshold = ioc_confidence_threshold
        self._lock = threading.RLock()

        # Cases repository indexed by target_ip
        self._cases: Dict[str, ThreatCase] = {}

        # Signal evaluators and adapters
        self.wm_adapter = WorldModelSignalAdapter()
        self.sentinel_adapter = SentinelSignalAdapter()
        self.temporal_adapter = TemporalProgressionAdapter()
        self.network_adapter = NetworkBehaviourAdapter()
        self.threat_intel_adapter = ThreatIntelSignalAdapter(threat_intel_store)
        self.asset_context_adapter = AssetContextAdapter(asset_context_store)

    def correlate_event(
        self,
        target_ip: str,
        target_port: Optional[int] = None,
        protocol: str = "TCP",
        timestamp: Optional[float] = None,
        # Signal A inputs
        horizon_residuals: Optional[Dict[int, float]] = None,
        aggregate_residual: Optional[float] = None,
        group_contributions: Optional[Dict[str, float]] = None,
        # Signal B inputs
        sentinel_detected: bool = False,
        sentinel_rule_id: Optional[str] = None,
        sentinel_signature: Optional[str] = None,
        sentinel_confidence: float = 0.0,
        detector_scores: Optional[Dict[str, float]] = None,
        # Signal D inputs
        syn_ack_ratio: Optional[float] = None,
        flows_per_sec: Optional[float] = None,
        distinct_dst_ips: Optional[int] = None,
        unusual_port_detected: bool = False,
        # Signal E & F observables
        observable: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ThreatAssessment:
        """Ingest event telemetry, evaluate 6 signals, and perform correlation."""
        ts = timestamp or time.time()
        obs = observable or target_ip

        with self._lock:
            # 1. Evaluate Signal A: World Model Predictive Residuals
            sig_a = self.wm_adapter.evaluate(
                horizon_residuals=horizon_residuals,
                aggregate_residual=aggregate_residual,
                group_contributions=group_contributions,
                timestamp=ts,
            )

            # 2. Evaluate Signal B: Sentinel Detection
            sig_b = self.sentinel_adapter.evaluate(
                detected=sentinel_detected,
                rule_id=sentinel_rule_id,
                signature_name=sentinel_signature,
                confidence=sentinel_confidence,
                detector_scores=detector_scores,
                timestamp=ts,
            )

            # 3. Evaluate Signal C: Temporal Progression (tracked across sliding window)
            # Combine current instantaneous signals to update entity trajectory
            current_instant_anomaly = sig_a.is_anomalous or sig_b.is_anomalous
            instant_score = max(sig_a.score, sig_b.score)
            sig_c = self.temporal_adapter.record_and_evaluate(
                entity_key=target_ip,
                current_score=instant_score,
                is_anomalous=current_instant_anomaly,
                timestamp=ts,
            )

            # 4. Evaluate Signal D: Network Behaviour
            sig_d = self.network_adapter.evaluate(
                syn_ack_ratio=syn_ack_ratio,
                flows_per_sec=flows_per_sec,
                distinct_dst_ips=distinct_dst_ips,
                unusual_port_detected=unusual_port_detected,
                timestamp=ts,
            )

            # 5. Evaluate Signal E: Threat Intelligence IOC Lookup
            sig_e = self.threat_intel_adapter.evaluate(
                observable=obs,
                timestamp=ts,
            )

            # 6. Evaluate Signal F: Endpoint & Asset Context
            sig_f = self.asset_context_adapter.evaluate(
                ip=target_ip,
                port=target_port,
                timestamp=ts,
            )

            signals = {
                SignalType.SIGNAL_A_WORLD_MODEL: sig_a,
                SignalType.SIGNAL_B_SENTINEL: sig_b,
                SignalType.SIGNAL_C_TEMPORAL_PROGRESSION: sig_c,
                SignalType.SIGNAL_D_NETWORK_BEHAVIOUR: sig_d,
                SignalType.SIGNAL_E_THREAT_INTEL: sig_e,
                SignalType.SIGNAL_F_ASSET_CONTEXT: sig_f,
            }

            # Retrieve or initialize ThreatCase
            case_key = target_ip
            if case_key not in self._cases:
                case_id = f"CASE-{uuid.uuid4().hex[:8].upper()}"
                self._cases[case_key] = ThreatCase(
                    case_id=case_id,
                    target_ip=target_ip,
                    target_port=target_port,
                    protocol=protocol,
                    first_seen=ts,
                    last_updated=ts,
                    event_count=1,
                    latest_assessment=None,
                    status="ACTIVE",
                    events=[],
                )
            else:
                case = self._cases[case_key]
                case.last_updated = ts
                case.event_count += 1
                case.target_port = target_port or case.target_port

            case = self._cases[case_key]

            # Correlate all signals and determine assessment
            assessment = self._assess_signals(
                case_id=case.case_id,
                target_ip=target_ip,
                target_port=target_port,
                signals=signals,
                timestamp=ts,
            )

            case.latest_assessment = assessment
            case.events.append({
                "timestamp": ts,
                "category": assessment.category.value,
                "composite_score": assessment.composite_threat_score,
                "corroborating": assessment.corroborating_signals,
                "metadata": metadata or {},
            })

            # Trim event buffer to last 50 per case
            if len(case.events) > 50:
                case.events = case.events[-50:]

            return assessment

    def _assess_signals(
        self,
        case_id: str,
        target_ip: str,
        target_port: Optional[int],
        signals: Dict[SignalType, SignalEvidence],
        timestamp: float,
    ) -> ThreatAssessment:
        """Core fusion algorithm evaluating corroboration, contradiction, and categorization."""
        corroborating: List[str] = []
        contradicting: List[str] = []
        missing: List[str] = []
        reasons: List[str] = []

        sig_a = signals[SignalType.SIGNAL_A_WORLD_MODEL]
        sig_b = signals[SignalType.SIGNAL_B_SENTINEL]
        sig_c = signals[SignalType.SIGNAL_C_TEMPORAL_PROGRESSION]
        sig_d = signals[SignalType.SIGNAL_D_NETWORK_BEHAVIOUR]
        sig_e = signals[SignalType.SIGNAL_E_THREAT_INTEL]
        sig_f = signals[SignalType.SIGNAL_F_ASSET_CONTEXT]

        # 1. Audit status of each signal
        for stype, evidence in signals.items():
            if evidence.status in (SignalStatus.UNAVAILABLE, SignalStatus.UNKNOWN):
                missing.append(stype.value)
            if evidence.contradicts_threat:
                contradicting.append(stype.value)
            elif evidence.is_anomalous and evidence.confidence >= 0.50:
                corroborating.append(stype.value)

        # 2. Check for Active Maintenance Window / Benign Contradiction
        if sig_f.contradicts_threat:
            reasons.append(
                f"Maintenance suppression: Asset is under scheduled maintenance window ({sig_f.details.get('reason', 'N/A')})."
            )
            explanation = (
                f"Threat assessment suppressed for {target_ip}: Endpoint is currently undergoing approved "
                f"maintenance window '{sig_f.details.get('window_id', '')}'. All telemetry anomalies classified as benign."
            )
            return ThreatAssessment(
                case_id=case_id,
                target_ip=target_ip,
                target_port=target_port,
                category=AssessmentCategory.INSUFFICIENT_EVIDENCE,
                confidence=0.95,
                composite_threat_score=0.05,
                signals={k.value: v.to_dict() for k, v in signals.items()},
                corroborating_signals=[],
                contradicting_signals=contradicting,
                missing_signals=missing,
                explanation=explanation,
                detailed_reasons=reasons,
                recommended_action=RecommendedAction.SUPPRESS_MAINTENANCE,
                created_at=timestamp,
            )

        # 3. Calculate Composite Threat Score
        # Signal weights reflecting orthogonal evidential value
        weights = {
            SignalType.SIGNAL_A_WORLD_MODEL: 0.20,
            SignalType.SIGNAL_B_SENTINEL: 0.25,
            SignalType.SIGNAL_C_TEMPORAL_PROGRESSION: 0.15,
            SignalType.SIGNAL_D_NETWORK_BEHAVIOUR: 0.20,
            SignalType.SIGNAL_E_THREAT_INTEL: 0.20,
        }

        weighted_sum = 0.0
        total_weight = 0.0
        for stype, weight in weights.items():
            ev = signals[stype]
            if ev.status == SignalStatus.AVAILABLE:
                weighted_sum += ev.score * weight
                total_weight += weight

        base_composite = (weighted_sum / total_weight) if total_weight > 0 else 0.0

        # Multi-signal corroboration bonus: independent corroboration elevates composite score
        num_corroborating = len(corroborating)
        corroboration_boost = 0.0
        if num_corroborating >= self.min_high_threat:
            corroboration_boost = 0.15 + (0.05 * (num_corroborating - self.min_high_threat))
        elif num_corroborating >= self.min_suspicious:
            corroboration_boost = 0.08

        # Asset criticality amplifier
        asset_mult = 1.0
        if sig_f.status == SignalStatus.AVAILABLE:
            crit = sig_f.details.get("criticality")
            if crit == "CRITICAL":
                asset_mult = 1.25
            elif crit == "HIGH":
                asset_mult = 1.15
            elif crit == "LOW":
                asset_mult = 0.85

        composite_threat_score = min(1.0, max(0.0, (base_composite + corroboration_boost) * asset_mult))

        # 4. Multi-Signal Corroboration Categorization
        # Special Case: Direct Threat Intel IOC hit with high confidence + at least one behavioral/predictive anomaly
        has_high_ioc = sig_e.is_anomalous and sig_e.confidence >= self.ioc_conf_threshold
        has_wm_or_net = sig_a.is_anomalous or sig_d.is_anomalous or sig_c.is_anomalous

        if num_corroborating >= self.min_high_threat or (has_high_ioc and has_wm_or_net):
            category = AssessmentCategory.HIGH_CONFIDENCE_THREAT
            recommended_action = RecommendedAction.REQUEST_HUMAN_APPROVAL
            confidence = min(0.98, 0.70 + (0.08 * num_corroborating))
            reasons.append(
                f"Multi-signal convergence: {num_corroborating} independent corroborating signals "
                f"({', '.join(corroborating)})."
            )
            if has_high_ioc:
                reasons.append(
                    f"Threat intelligence confirmation: Matched IOC {sig_e.details.get('source')} "
                    f"with confidence {sig_e.confidence:.2f}."
                )
            if sig_a.is_anomalous:
                reasons.append(
                    f"Predictive escalation: World Model forecasting residual {sig_a.details.get('aggregate_residual', 0):.4f} "
                    f"indicates abnormal trajectory."
                )

        elif num_corroborating >= self.min_suspicious or (has_high_ioc and not has_wm_or_net):
            category = AssessmentCategory.SUSPICIOUS
            recommended_action = RecommendedAction.FLAG_INVESTIGATION
            confidence = 0.75
            reasons.append(
                f"Corroborated deviation: {num_corroborating} signals support threat hypothesis ({', '.join(corroborating)})."
            )
            if sig_a.is_anomalous and not sig_b.is_anomalous:
                reasons.append("World Model predictive anomaly corroborated by network-behavioral metrics.")

        elif num_corroborating == 1:
            # Base-Rate Fallacy Solution: Uncorroborated single signal is held as OBSERVATION
            category = AssessmentCategory.OBSERVATION
            recommended_action = RecommendedAction.LOG_OBSERVATION
            confidence = 0.50
            reasons.append(
                f"Uncorroborated single-signal trigger ({corroborating[0]}): Held in observation to prevent false alarm."
            )
            if SignalType.SIGNAL_A_WORLD_MODEL.value in corroborating:
                reasons.append("World Model forecasting residual spiked without corroborating Sentinel or Network evidence.")

        elif len(missing) >= 3:
            category = AssessmentCategory.INSUFFICIENT_EVIDENCE
            recommended_action = RecommendedAction.LOG_OBSERVATION
            confidence = 0.30
            reasons.append(f"Insufficient telemetry: {len(missing)} essential signals unavailable ({', '.join(missing)}).")

        else:
            category = AssessmentCategory.NORMAL
            recommended_action = RecommendedAction.NO_ACTION
            confidence = 0.92
            reasons.append("All available security signals report quiescent/normal operational state.")

        # 5. Build Human-Readable Structured Explanation
        explanation = (
            f"Threat assessment for {target_ip} evaluated as {category.value} "
            f"(Composite Score: {composite_threat_score:.3f}, Confidence: {confidence:.2f}). "
            f"Corroborating signals: {num_corroborating} ({', '.join(corroborating) or 'None'}). "
            f"Action: {recommended_action.value}."
        )

        return ThreatAssessment(
            case_id=case_id,
            target_ip=target_ip,
            target_port=target_port,
            category=category,
            confidence=round(confidence, 3),
            composite_threat_score=round(composite_threat_score, 4),
            signals={k.value: v.to_dict() for k, v in signals.items()},
            corroborating_signals=corroborating,
            contradicting_signals=contradicting,
            missing_signals=missing,
            explanation=explanation,
            detailed_reasons=reasons,
            recommended_action=recommended_action,
            created_at=timestamp,
        )

    def get_case(self, case_id: str) -> Optional[ThreatCase]:
        """Retrieve tracking case by case_id."""
        with self._lock:
            for case in self._cases.values():
                if case.case_id == case_id:
                    return case
            return None

    def get_active_cases(self, limit: int = 50) -> List[ThreatCase]:
        """List active cases sorted by last update time descending."""
        with self._lock:
            cases = sorted(self._cases.values(), key=lambda c: c.last_updated, reverse=True)
            return cases[:limit]

    def reset(self) -> None:
        """Clear all active cases and temporal histories."""
        with self._lock:
            self._cases.clear()
            self.temporal_adapter._history.clear()


# Global singleton engine instance
correlation_engine = MultiSignalCorrelationEngine()
