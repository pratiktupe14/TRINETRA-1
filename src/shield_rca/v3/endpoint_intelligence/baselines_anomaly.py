"""Causal statistical behavioural baselines & explainable anomaly assessment (Phase 9.4).

Extends Phase 7.1 `EndpointAnomalyDetector` with rolling median, MAD, EWMA, quantiles,
warm-up, cooldown, and baseline freezing during unresolved anomalies.
NEVER labels statistical deviation scores as attack probabilities!
"""

from __future__ import annotations

import hashlib
import math
import statistics
import time
from collections import deque
from typing import Any

from shield_rca.v3.endpoint_intelligence.models import AnomalyCategory


class CausalBehaviouralBaseline:
    """Strictly causal baseline engine (zero future leakage; freezes on anomaly)."""

    def __init__(
        self,
        *,
        warmup_samples: int = 8,
        window_size: int = 60,
        ewma_alpha: float = 0.25,
        z_threshold: float = 3.5,
        cooldown_s: float = 30.0,
    ) -> None:
        self.warmup_samples = warmup_samples
        self.window_size = window_size
        self.ewma_alpha = ewma_alpha
        self.z_threshold = z_threshold
        self.cooldown_s = cooldown_s
        self._windows: dict[str, deque[float]] = {}
        self._ewma: dict[str, float] = {}
        self._frozen: dict[str, bool] = {}
        self._last_alert_ts: dict[str, float] = {}
        self.version = "baseline-causal-v1.0"

    def freeze(self, metric_name: str, frozen: bool = True) -> None:
        self._frozen[metric_name] = frozen

    def observe(
        self,
        endpoint_ref: str,
        metric_name: str,
        value: float | None,
        *,
        now_ts: float | None = None,
    ) -> dict[str, Any]:
        ts = now_ts if now_ts is not None else time.time()
        iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))
        obs_id = "ano_" + hashlib.sha256(f"{endpoint_ref}|{metric_name}|{ts}|{value}".encode()).hexdigest()[:12]

        if value is None or not math.isfinite(float(value)):
            return {
                "observation_id": obs_id, "endpoint_ref": endpoint_ref, "metric_category": metric_name,
                "category": AnomalyCategory.INSUFFICIENT_EVIDENCE.value,
                "baseline_value": None, "observed_value": None, "deviation_magnitude": None,
                "evidence": {"reason": "Missing or non-finite metric value"},
                "missing_info": f"{metric_name} sensor unavailable",
                "confidence_category": "LOW",
                "review_recommendation": "Verify collector health and sensor availability.",
                "observed_at": iso,
            }

        v = float(value)
        key = f"{endpoint_ref}:{metric_name}"
        win = self._windows.setdefault(key, deque(maxlen=self.window_size))
        n = len(win)

        if n < self.warmup_samples:
            if not self._frozen.get(key):
                win.append(v)
                self._ewma[key] = v if key not in self._ewma else (self.ewma_alpha * v + (1 - self.ewma_alpha) * self._ewma[key])
            return {
                "observation_id": obs_id, "endpoint_ref": endpoint_ref, "metric_category": metric_name,
                "category": AnomalyCategory.WARMING_UP.value,
                "baseline_value": round(statistics.median(win), 3), "observed_value": round(v, 3), "deviation_magnitude": 0.0,
                "evidence": {"samples_collected": len(win), "warmup_required": self.warmup_samples, "baseline_version": self.version},
                "missing_info": f"Need {max(0, self.warmup_samples - len(win))} more baseline samples",
                "confidence_category": "LOW",
                "review_recommendation": "Continue baseline warm-up before assessing deviations.",
                "observed_at": iso,
            }

        med = statistics.median(win)
        abs_devs = [abs(x - med) for x in win]
        mad = statistics.median(abs_devs)
        # Robust modified z-score (with safe floor when series is constant)
        scale = max(1.4826 * mad, 0.05 * max(abs(med), 1.0), 0.5)
        mod_z = abs(v - med) / scale
        sorted_w = sorted(win)
        p95 = sorted_w[min(len(sorted_w) - 1, int(0.95 * len(sorted_w)))]

        in_cooldown = (ts - self._last_alert_ts.get(key, 0.0)) < self.cooldown_s
        if mod_z >= self.z_threshold * 1.6:
            cat = AnomalyCategory.HEALTH_DEGRADATION.value if "ram" in metric_name or "cpu" in metric_name or "disk" in metric_name else AnomalyCategory.REVIEW_REQUIRED.value
            conf = "HIGH"
            rec_text = "Investigate resource/health degradation; NOT automatically a cybersecurity incident."
            self._frozen[key] = True  # Do NOT absorb abnormal observation into trusted baseline
            if not in_cooldown:
                self._last_alert_ts[key] = ts
        elif mod_z >= self.z_threshold:
            cat = AnomalyCategory.SUSTAINED_DEVIATION.value if self._frozen.get(key) else AnomalyCategory.UNUSUAL.value
            conf = "MEDIUM"
            rec_text = "Monitor metric trend; confirm whether workload change is expected."
            self._frozen[key] = True
            if not in_cooldown:
                self._last_alert_ts[key] = ts
        else:
            cat = AnomalyCategory.NORMAL.value
            conf = "HIGH"
            rec_text = "Within expected causal baseline."
            if not self._frozen.get(key):
                win.append(v)
                self._ewma[key] = self.ewma_alpha * v + (1 - self.ewma_alpha) * self._ewma[key]

        return {
            "observation_id": obs_id,
            "endpoint_ref": endpoint_ref,
            "metric_category": metric_name,
            "category": cat,
            "baseline_value": round(med, 3),
            "observed_value": round(v, 3),
            "deviation_magnitude": round(mod_z, 3),
            "evidence": {
                "mad": round(mad, 3),
                "ewma": round(self._ewma.get(key, med), 3),
                "p95": round(p95, 3),
                "window_samples": len(win),
                "baseline_frozen": bool(self._frozen.get(key)),
                "baseline_version": self.version,
                "is_attack_probability": False,
            },
            "missing_info": "",
            "confidence_category": conf,
            "review_recommendation": rec_text,
            "observed_at": iso,
        }
