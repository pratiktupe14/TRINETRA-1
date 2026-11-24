r"""TRINETRA Phase 3.2: Redesigned Temporal Progression Engine (Signal C).

Addresses Phase 3.1 Audit Findings:
- Eliminates synthetic shortcuts and label-conditioned variables.
- Eliminates double-counting with Signal D (Network Behaviour).
- Operates on genuine chronological telemetry without future lookahead.

Mathematical Foundations:
- Delta: \Delta S_t = S_t - S_{t-1}
- Rate of Change: R_t = (S_t - S_{t-1}) / \Delta t
- EWMA: \text{EWMA}_t = \alpha S_t + (1 - \alpha) \text{EWMA}_{t-1}
- Rolling Robust Spread: \text{MAD}(S) = \text{median}(|S - \text{median}(S)|)
- Robust Temporal Z-score: Z_t^{temp} = (S_t - \text{median}(S)) / (1.4826 \cdot \text{MAD} + \epsilon)
- Multi-Window Persistence & Acceleration Tracking
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from shield_rca.threat_intel.signals import (
    SeverityLevel,
    SignalEvidence,
    SignalStatus,
    SignalType,
)


@dataclass
class TemporalObservation:
    """A single chronological measurement of a network statistic."""

    timestamp: float
    value: float
    dimension_name: str


@dataclass
class TemporalProfile:
    """Historical profile tracked per entity/metric."""

    history: deque = field(default_factory=lambda: deque(maxlen=30))
    ewma: Optional[float] = None
    last_timestamp: Optional[float] = None
    last_value: Optional[float] = None
    consecutive_deviations: int = 0
    total_observations: int = 0


class RedesignedTemporalEngine:
    """Evaluates multi-window temporal progression, acceleration, and persistence.

    Consumes raw measurable statistics (rates, ratios, packet sizes, or residuals),
    NOT instantaneous anomaly outputs of other detectors, avoiding double-counting.
    """

    def __init__(
        self,
        history_window_size: int = 20,
        ewma_alpha: float = 0.20,
        persistence_min_windows: int = 3,
        robust_z_threshold: float = 3.0,
        min_dt_seconds: float = 0.001,
    ) -> None:
        self.window_size = history_window_size
        self.ewma_alpha = ewma_alpha
        self.persistence_min_windows = persistence_min_windows
        self.robust_z_threshold = robust_z_threshold
        self.min_dt = min_dt_seconds
        self._profiles: Dict[str, TemporalProfile] = {}

    def reset(self) -> None:
        """Reset all temporal state tracking."""
        self._profiles.clear()

    def update_and_evaluate(
        self,
        entity_key: str,
        statistic_value: float,
        timestamp: float,
        statistic_name: str = "macro_rate",
    ) -> SignalEvidence:
        """Process a new observation and compute temporal progression evidence."""
        if math.isnan(statistic_value) or math.isinf(statistic_value):
            return SignalEvidence(
                signal_type=SignalType.SIGNAL_C_TEMPORAL_PROGRESSION,
                status=SignalStatus.UNAVAILABLE,
                score=0.0,
                severity=SeverityLevel.NONE,
                confidence=0.0,
                is_anomalous=False,
                contradicts_threat=False,
                provenance="TemporalEngine_NaNGuard",
                timestamp=timestamp,
                summary=f"Invalid statistic value for {entity_key}: {statistic_value}",
            )

        profile_key = f"{entity_key}:{statistic_name}"
        if profile_key not in self._profiles:
            self._profiles[profile_key] = TemporalProfile(
                history=deque(maxlen=self.window_size)
            )

        prof = self._profiles[profile_key]
        prof.total_observations += 1

        # 1. Delta and Rate of Change (\Delta S / \Delta t)
        delta_s = 0.0
        rate_of_change = 0.0
        dt = 0.0

        if prof.last_timestamp is not None and prof.last_value is not None:
            dt = max(self.min_dt, timestamp - prof.last_timestamp)
            delta_s = statistic_value - prof.last_value
            rate_of_change = delta_s / dt

        # 2. EWMA update
        if prof.ewma is None:
            prof.ewma = statistic_value
        else:
            prof.ewma = self.ewma_alpha * statistic_value + (1.0 - self.ewma_alpha) * prof.ewma

        # Append to history
        prof.history.append((timestamp, statistic_value))
        prof.last_timestamp = timestamp
        prof.last_value = statistic_value

        # Need at least 5 observations for meaningful temporal statistics
        if len(prof.history) < 5:
            return SignalEvidence(
                signal_type=SignalType.SIGNAL_C_TEMPORAL_PROGRESSION,
                status=SignalStatus.AVAILABLE,
                score=0.0,
                severity=SeverityLevel.NONE,
                confidence=0.50,
                is_anomalous=False,
                contradicts_threat=False,
                provenance="TemporalEngine_Warmup",
                timestamp=timestamp,
                summary=f"Temporal warmup ({len(prof.history)}/5 observations for {entity_key})",
                details={
                    "statistic_name": statistic_name,
                    "history_len": len(prof.history),
                    "ewma": round(prof.ewma, 4),
                },
            )

        # 3. Rolling Robust Statistics (Median and MAD)
        values = np.array([v for _, v in prof.history], dtype=np.float64)
        median_val = float(np.median(values))
        abs_dev = np.abs(values - median_val)
        mad_val = float(np.median(abs_dev))
        # Safe scale with relative scale floor to prevent division-by-epsilon spike when MAD is 0
        scale_floor = max(0.05 * abs(median_val), 0.10)
        safe_scale = max(1.4826 * mad_val, scale_floor)

        # Robust Z-score of current value
        robust_z = abs(statistic_value - median_val) / safe_scale

        # 4. Multi-Window Persistence Tracking
        is_deviating = robust_z >= self.robust_z_threshold
        if is_deviating:
            prof.consecutive_deviations += 1
        else:
            prof.consecutive_deviations = max(0, prof.consecutive_deviations - 1)

        is_persistent = prof.consecutive_deviations >= self.persistence_min_windows

        # 5. Trend & Acceleration Calculation (Slope over recent sub-windows)
        half_len = len(values) // 2
        older_sub = values[:half_len]
        recent_sub = values[half_len:]
        sub_trend = float(np.mean(recent_sub) - np.mean(older_sub))
        is_accelerating = sub_trend > safe_scale

        # 6. Composite Score & Severity Level
        # Normalized score: 0 to 1 based on persistence and deviation magnitude
        norm_deviation = min(1.0, robust_z / 10.0)
        norm_persistence = min(1.0, prof.consecutive_deviations / (self.persistence_min_windows * 2))
        progression_score = 0.5 * norm_deviation + 0.5 * norm_persistence

        # Distinguish sudden benign burst vs persistent malicious drift:
        # A single sudden spike has high norm_deviation but low persistence -> LOW/MEDIUM
        # A sustained regime shift has high persistence -> HIGH/CRITICAL
        if is_persistent and robust_z >= 5.0:
            severity = SeverityLevel.CRITICAL
        elif is_persistent or (is_deviating and is_accelerating):
            severity = SeverityLevel.HIGH
        elif is_deviating:
            severity = SeverityLevel.MEDIUM
        elif robust_z >= 2.0:
            severity = SeverityLevel.LOW
        else:
            severity = SeverityLevel.NONE

        is_anom = (severity in (SeverityLevel.HIGH, SeverityLevel.CRITICAL))

        summary = (
            f"Temporal [{statistic_name}]: Z_robust={robust_z:.2f}, "
            f"Rate={rate_of_change:+.3f}/s, Persistent={is_persistent} ({prof.consecutive_deviations} wins), "
            f"Severity={severity.value}"
        )

        return SignalEvidence(
            signal_type=SignalType.SIGNAL_C_TEMPORAL_PROGRESSION,
            status=SignalStatus.AVAILABLE,
            score=round(progression_score, 4),
            severity=severity,
            confidence=0.85 if len(prof.history) >= 10 else 0.70,
            is_anomalous=is_anom,
            contradicts_threat=False,
            provenance="RedesignedTemporalEngine",
            timestamp=timestamp,
            summary=summary,
            details={
                "statistic_name": statistic_name,
                "current_value": round(statistic_value, 5),
                "delta_s": round(delta_s, 5),
                "rate_of_change": round(rate_of_change, 5),
                "ewma": round(prof.ewma, 5),
                "median": round(median_val, 5),
                "mad": round(mad_val, 5),
                "robust_z": round(robust_z, 3),
                "consecutive_deviations": prof.consecutive_deviations,
                "is_persistent": is_persistent,
                "is_accelerating": is_accelerating,
            },
        )
