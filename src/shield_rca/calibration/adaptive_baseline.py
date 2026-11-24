"""TRINETRA Phase 3.2: Adaptive Benign-Baseline Calibration Engine.

Addresses Phase 3.1 Audit Findings:
- Domain shift & threshold non-transferability (e.g. 0.0076 vs 0.88 benign residual).
- Prevents catastrophic false positive cascades across distinct environments.
- Protects baseline against malicious contamination via robust statistics and suspicious-window exclusion.

Operational States:
- INSUFFICIENT_BASELINE: Cold-start, warmup period.
- BASELINE_STABLE: Adequate sample size, low variance, quiescent network.
- BASELINE_UPDATING: Normal incremental updates under verified benign conditions.
- BASELINE_FROZEN: Suspicious activity or persistent drift detected; baseline update halted.
- DRIFT_SUSPECTED: Significant environmental shift observed.
- RECALIBRATION_REQUIRED: Structural change exceeds safe adaptation bounds.
"""

from __future__ import annotations

import copy
import math
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


class BaselineStatus(str, Enum):
    """Operational status of the adaptive baseline."""

    INSUFFICIENT_BASELINE = "INSUFFICIENT_BASELINE"
    BASELINE_STABLE = "BASELINE_STABLE"
    BASELINE_UPDATING = "BASELINE_UPDATING"
    BASELINE_FROZEN = "BASELINE_FROZEN"
    DRIFT_SUSPECTED = "DRIFT_SUSPECTED"
    RECALIBRATION_REQUIRED = "RECALIBRATION_REQUIRED"


@dataclass
class BaselineSnapshot:
    """Historical snapshot of a trusted baseline state for audit and rollback."""

    version: int
    timestamp: float
    observation_count: int
    median_vector: np.ndarray
    mad_vector: np.ndarray
    percentile_99: float
    percentile_99_5: float
    description: str


@dataclass
class CalibrationAssessment:
    """Evaluation result for a new observation against the adaptive baseline."""

    status: BaselineStatus
    robust_anomaly_score: float  # Z_robust max over features
    is_anomaly: bool
    is_suspicious_for_contamination: bool
    baseline_confidence: float  # 0.0 to 1.0
    threshold_applied: float
    feature_deviations: Dict[str, float] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


class AdaptiveBaselineCalibrator:
    """Estimates normal local network behaviour and detects statistically significant deviations.

    Invariants:
    - Never uses ground-truth labels.
    - Excludes suspicious windows from updating the baseline (anti-contamination).
    - Maintains versioned snapshots for instant rollback.
    - Freezes updates when persistent drift or attack bursts occur.
    """

    def __init__(
        self,
        feature_dim: int = 280,
        min_observations_for_trust: int = 50,
        warmup_observations: int = 20,
        suspicious_z_threshold: float = 3.5,
        anomaly_z_threshold: float = 4.5,
        drift_z_threshold: float = 3.0,
        max_drift_consecutive_windows: int = 5,
        learning_rate: float = 0.02,
        history_buffer_size: int = 500,
        epsilon: float = 1e-4,
    ) -> None:
        self.feature_dim = feature_dim
        self.min_observations = min_observations_for_trust
        self.warmup_observations = warmup_observations
        self.suspicious_z_threshold = suspicious_z_threshold
        self.anomaly_z_threshold = anomaly_z_threshold
        self.drift_z_threshold = drift_z_threshold
        self.max_drift_consecutive = max_drift_consecutive_windows
        self.learning_rate = learning_rate
        self.history_buffer_size = history_buffer_size
        self.epsilon = epsilon

        # State tracking
        self.status: BaselineStatus = BaselineStatus.INSUFFICIENT_BASELINE
        self._history_buffer: deque = deque(maxlen=history_buffer_size)
        self._consecutive_drift_count: int = 0
        self._consecutive_suspicious_count: int = 0
        self._current_version: int = 1
        self._snapshots: List[BaselineSnapshot] = []

        # Baseline parameters
        self._median: Optional[np.ndarray] = None
        self._mad: Optional[np.ndarray] = None
        self._p99: Optional[float] = None
        self._p99_5: Optional[float] = None

    @property
    def is_trusted(self) -> bool:
        """True if baseline has accumulated enough observations and is not in failure state."""
        return (
            len(self._history_buffer) >= self.min_observations
            and self.status not in (BaselineStatus.INSUFFICIENT_BASELINE, BaselineStatus.RECALIBRATION_REQUIRED)
        )

    @property
    def confidence(self) -> float:
        """Confidence score [0, 1] of the baseline calibration."""
        n = len(self._history_buffer)
        if n < self.warmup_observations:
            return 0.0
        if n < self.min_observations:
            return 0.5 * (n / self.min_observations)
        if self.status == BaselineStatus.BASELINE_FROZEN:
            return 0.70
        if self.status == BaselineStatus.DRIFT_SUSPECTED:
            return 0.60
        if self.status == BaselineStatus.RECALIBRATION_REQUIRED:
            return 0.20
        return 0.95

    def fit_offline_benign_window(self, benign_features: np.ndarray, timestamp: float = 0.0) -> None:
        """Initialize baseline from a trusted offline benign calibration batch."""
        if benign_features.shape[1] != self.feature_dim:
            raise ValueError(f"Dim mismatch: expected {self.feature_dim}, got {benign_features.shape[1]}")

        for row in benign_features:
            self._history_buffer.append(row)

        self._recompute_baseline_parameters()
        if len(self._history_buffer) >= self.min_observations:
            self.status = BaselineStatus.BASELINE_STABLE
        else:
            self.status = BaselineStatus.INSUFFICIENT_BASELINE

        self._save_snapshot(timestamp, description="Initial offline benign calibration")

    def _recompute_baseline_parameters(self) -> None:
        """Recalculate robust median, MAD, and quantile thresholds from history."""
        if len(self._history_buffer) == 0:
            return

        mat = np.array(self._history_buffer, dtype=np.float64)
        self._median = np.median(mat, axis=0)
        abs_dev = np.abs(mat - self._median)
        self._mad = np.median(abs_dev, axis=0)

        # Aggregate scalar robust anomaly scores across history to compute percentiles
        scale_floor = np.maximum(0.05 * np.abs(self._median), 0.10)
        scales = np.maximum(1.4826 * self._mad, scale_floor)
        z_scores = np.max(np.abs(mat - self._median) / scales, axis=1)
        self._p99 = float(np.percentile(z_scores, 99.0))
        self._p99_5 = float(np.percentile(z_scores, 99.5))

    def evaluate_and_update(self, sample_features: np.ndarray, timestamp: float) -> CalibrationAssessment:
        """Process a single incoming feature vector during online telemetry."""
        if sample_features.shape != (self.feature_dim,):
            raise ValueError(f"Expected shape ({self.feature_dim},), got {sample_features.shape}")

        # Check for NaN / Inf
        if np.isnan(sample_features).any() or np.isinf(sample_features).any():
            return CalibrationAssessment(
                status=self.status,
                robust_anomaly_score=float("nan"),
                is_anomaly=False,
                is_suspicious_for_contamination=True,
                baseline_confidence=0.0,
                threshold_applied=0.0,
                metadata={"error": "NaN or Inf in sample features"},
            )

        # If warmup / insufficient baseline:
        if not self.is_trusted:
            self._history_buffer.append(sample_features)
            if len(self._history_buffer) >= self.min_observations:
                self._recompute_baseline_parameters()
                self.status = BaselineStatus.BASELINE_STABLE
                self._save_snapshot(timestamp, description="Warmup completed, baseline established")

            return CalibrationAssessment(
                status=BaselineStatus.INSUFFICIENT_BASELINE,
                robust_anomaly_score=0.0,
                is_anomaly=False,
                is_suspicious_for_contamination=False,
                baseline_confidence=self.confidence,
                threshold_applied=0.0,
                metadata={"warmup_count": len(self._history_buffer), "min_required": self.min_observations},
            )

        # Calculate robust anomaly score against current trusted baseline
        scale_floor = np.maximum(0.05 * np.abs(self._median), 0.10)
        scales = np.maximum(1.4826 * self._mad, scale_floor)
        z_vector = np.abs(sample_features - self._median) / scales
        max_z = float(np.max(z_vector))
        mean_z = float(np.mean(z_vector))

        # Check contamination criteria
        is_suspicious = max_z >= self.suspicious_z_threshold
        threshold_to_use = self._p99_5 if self._p99_5 is not None else self.anomaly_z_threshold
        is_anomaly = max_z >= threshold_to_use

        # Baseline Contamination Protection:
        # If suspicious, DO NOT append to history buffer or update baseline!
        if is_suspicious:
            self._consecutive_suspicious_count += 1
            if self._consecutive_suspicious_count >= self.max_drift_consecutive:
                self.status = BaselineStatus.BASELINE_FROZEN
        else:
            self._consecutive_suspicious_count = 0
            # Check for environmental drift
            if mean_z >= self.drift_z_threshold:
                self._consecutive_drift_count += 1
                if self._consecutive_drift_count >= self.max_drift_consecutive:
                    self.status = BaselineStatus.DRIFT_SUSPECTED
            else:
                self._consecutive_drift_count = max(0, self._consecutive_drift_count - 1)
                if self.status == BaselineStatus.BASELINE_FROZEN and self._consecutive_suspicious_count == 0:
                    self.status = BaselineStatus.BASELINE_STABLE

            # Safe incremental online update for benign samples
            if self.status in (BaselineStatus.BASELINE_STABLE, BaselineStatus.BASELINE_UPDATING):
                self._history_buffer.append(sample_features)
                # Bounded incremental update of median vector
                diff = sample_features - self._median
                self._median += self.learning_rate * np.sign(diff) * np.minimum(np.abs(diff), scales)
                self.status = BaselineStatus.BASELINE_UPDATING

        return CalibrationAssessment(
            status=self.status,
            robust_anomaly_score=round(max_z, 4),
            is_anomaly=is_anomaly,
            is_suspicious_for_contamination=is_suspicious,
            baseline_confidence=round(self.confidence, 3),
            threshold_applied=round(threshold_to_use, 4),
            feature_deviations={"max_z": max_z, "mean_z": mean_z},
            metadata={
                "history_size": len(self._history_buffer),
                "consecutive_suspicious": self._consecutive_suspicious_count,
                "current_version": self._current_version,
            },
        )

    def _save_snapshot(self, timestamp: float, description: str) -> None:
        """Capture a snapshot of the current baseline parameters."""
        if self._median is None or self._mad is None:
            return
        snapshot = BaselineSnapshot(
            version=self._current_version,
            timestamp=timestamp,
            observation_count=len(self._history_buffer),
            median_vector=np.copy(self._median),
            mad_vector=np.copy(self._mad),
            percentile_99=self._p99 or 0.0,
            percentile_99_5=self._p99_5 or 0.0,
            description=description,
        )
        self._snapshots.append(snapshot)
        self._current_version += 1

    def rollback_to_snapshot(self, version: int) -> bool:
        """Restore baseline parameters to a previously trusted snapshot."""
        target = next((s for s in self._snapshots if s.version == version), None)
        if target is None:
            return False

        self._median = np.copy(target.median_vector)
        self._mad = np.copy(target.mad_vector)
        self._p99 = target.percentile_99
        self._p99_5 = target.percentile_99_5
        self.status = BaselineStatus.BASELINE_STABLE
        self._consecutive_suspicious_count = 0
        self._consecutive_drift_count = 0
        return True

    def get_version_history(self) -> List[Dict[str, Any]]:
        """Return audit trail of all baseline snapshots."""
        return [
            {
                "version": s.version,
                "timestamp": s.timestamp,
                "observation_count": s.observation_count,
                "percentile_99": round(s.percentile_99, 4),
                "percentile_99_5": round(s.percentile_99_5, 4),
                "description": s.description,
            }
            for s in self._snapshots
        ]
