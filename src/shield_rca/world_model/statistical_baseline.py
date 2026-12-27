"""TRINETRA Phase 6.6.2 Independent Statistical Intelligence Baseline.

Replaces the self-referencing ``stat_p = curr_prob`` behavior in shadow inference with an
independently computed, zero-model-leakage statistical anomaly score derived solely from:
- Training-fitted preprocessing distribution parameters (z-score space where train mean ~ 0, std ~ 1),
- Robust trimmed/MAD z-deviation across active non-constant features,
- Causal within-session EWMA temporal drift, and
- Group-wise statistical excursion across canonical feature groups.

Important Scientific Contract:
- Outputs a bounded [0, 1] ``statistical_anomaly_score``, NOT a calibrated attack probability.
- Fitted parameters come exclusively from approved training preprocessors (zero runtime refitting).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any

import numpy as np


_GROUP_SLICES_280D: dict[str, tuple[int, int]] = {
    "continuous": (0, 150),
    "flags": (150, 198),
    "rates_ratios": (198, 264),
    "protocol": (264, 270),
    "metadata": (270, 280),
}


@dataclass(frozen=True)
class StatisticalBaselineOutput:
    """Separated statistical anomaly diagnostics (strictly distinct from attack probabilities)."""

    statistical_anomaly_score: float
    mad_z_score: float
    rms_z_deviation: float
    ewma_temporal_drift: float
    top_k_z_mean: float
    active_feature_count: int
    group_z_drift: dict[str, float]
    is_calibrated_probability: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "statistical_anomaly_score": round(self.statistical_anomaly_score, 6),
            "mad_z_score": round(self.mad_z_score, 6),
            "rms_z_deviation": round(self.rms_z_deviation, 6),
            "ewma_temporal_drift": round(self.ewma_temporal_drift, 6),
            "top_k_z_mean": round(self.top_k_z_mean, 6),
            "active_feature_count": self.active_feature_count,
            "group_z_drift": {k: round(float(v), 5) for k, v in self.group_z_drift.items()},
            "is_calibrated_probability": False,
        }


class IndependentStatisticalMonitor:
    """Stateful causal per-session MAD + RMS-Z + EWMA anomaly baseline over preprocessed z-states."""

    def __init__(self, *, ewma_alpha: float = 0.15) -> None:
        self.ewma_alpha = float(np.clip(ewma_alpha, 0.01, 0.90))
        self._lock = threading.Lock()
        self._session_ewma: dict[str, np.ndarray] = {}
        self._session_steps: dict[str, int] = {}

    def reset_session(self, session_id: str) -> None:
        with self._lock:
            self._session_ewma.pop(session_id, None)
            self._session_steps.pop(session_id, None)

    def score_batch(
        self,
        *,
        z_curr: np.ndarray,
        effective_mask: np.ndarray,
        session_id: str,
    ) -> list[StatisticalBaselineOutput]:
        """Score a chronological sequence [B, D] of already training-standardized z vectors."""
        z_arr = np.asarray(z_curr, dtype=np.float32)
        m_arr = np.asarray(effective_mask, dtype=np.float32)
        if z_arr.ndim == 1:
            z_arr = z_arr.reshape(1, -1)
            m_arr = m_arr.reshape(1, -1)

        out: list[StatisticalBaselineOutput] = []
        with self._lock:
            ewma = self._session_ewma.get(session_id)
            steps = self._session_steps.get(session_id, 0)
            for row_idx in range(len(z_arr)):
                z = z_arr[row_idx]
                m = m_arr[row_idx] > 0.5
                active_cnt = int(np.sum(m))
                if active_cnt == 0:
                    out.append(
                        StatisticalBaselineOutput(
                            statistical_anomaly_score=0.0,
                            mad_z_score=0.0,
                            rms_z_deviation=0.0,
                            ewma_temporal_drift=0.0,
                            top_k_z_mean=0.0,
                            active_feature_count=0,
                            group_z_drift={},
                        )
                    )
                    continue

                abs_z = np.abs(z[m])
                # In training-standardized space (mean=0, std=1), nominal |z| median ~ 0.6745
                mad_z = float(np.median(abs_z)) / 0.6745
                rms_z = float(np.sqrt(np.mean(abs_z * abs_z)))
                k = min(15, len(abs_z))
                top_k_z = float(np.mean(np.partition(abs_z, -k)[-k:]))

                if ewma is None or ewma.shape != z.shape:
                    ewma = z.copy()
                    ewma_drift = 0.0
                else:
                    ewma_drift = float(np.mean(np.abs(z[m] - ewma[m])))
                    ewma = (1.0 - self.ewma_alpha) * ewma + self.ewma_alpha * z
                steps += 1

                group_drift: dict[str, float] = {}
                if len(z) == 280:
                    for gname, (s, e) in _GROUP_SLICES_280D.items():
                        gm = m[s:e]
                        group_drift[gname] = float(np.mean(np.abs(z[s:e][gm]))) if np.any(gm) else 0.0
                else:
                    group_drift["native_65d"] = float(np.mean(abs_z))

                # Smooth monotonic anomaly index calibrated on N(0,1) expectations (rms~1.0, top15~2.2)
                # Center around rms=1.6 / topk=3.2 so nominal benign z~1 scores ~0.12-0.25, never 0.95
                raw_idx = 0.40 * max(0.0, rms_z - 1.2) + 0.35 * max(0.0, top_k_z - 2.6) + 0.25 * max(0.0, ewma_drift - 0.5)
                anom = float(1.0 / (1.0 + np.exp(-np.clip((raw_idx - 1.8) * 1.15, -20.0, 20.0))))

                out.append(
                    StatisticalBaselineOutput(
                        statistical_anomaly_score=round(anom, 6),
                        mad_z_score=round(mad_z, 6),
                        rms_z_deviation=round(rms_z, 6),
                        ewma_temporal_drift=round(ewma_drift, 6),
                        top_k_z_mean=round(top_k_z, 6),
                        active_feature_count=active_cnt,
                        group_z_drift=group_drift,
                    )
                )

            if ewma is not None:
                if len(self._session_ewma) >= 64 and session_id not in self._session_ewma:
                    self._session_ewma.clear()
                    self._session_steps.clear()
                self._session_ewma[session_id] = ewma
                self._session_steps[session_id] = steps
        return out
