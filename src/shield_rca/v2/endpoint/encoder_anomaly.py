"""Endpoint State Encoder & Causal Statistical Anomaly Detector (Phase 7.1).

Strictly separated from the v1.0 280-D Network World Model input.
Uncalibrated anomaly scores are explicitly NEVER labeled as attack probabilities.
"""

from __future__ import annotations

import math
import statistics
import time
import uuid
from collections import deque
from typing import Any

from ..endpoint_schema import (
    AntivirusStatus,
    CollectionPermissionStatus,
    DeviceIdentity,
    EndpointStateRecord,
    EvidenceProvenance,
    FirewallStatus,
    OSInfo,
    ResourceUtilization,
)


class EndpointStateEncoder:
    """Encodes real collected telemetry into versioned EndpointStateRecord v2.0.0."""

    def encode(
        self,
        *,
        device_info: dict[str, Any],
        os_info: dict[str, Any] | None,
        resources: dict[str, Any] | None,
        av_posture: dict[str, Any] | None,
        fw_posture: dict[str, Any] | None,
        missing_features: list[str] | None = None,
    ) -> dict[str, Any]:
        ident = device_info.get("identity") or {
            "device_id": device_info["device_id"],
            "hostname_hash": device_info["hostname_hash"],
            "managed_scope": "AUTHORIZED_LOCAL",
        }
        rec = EndpointStateRecord(
            provenance=EvidenceProvenance.LOCAL_READ_ONLY_AGENT,
            permission_status=CollectionPermissionStatus.READ_ONLY,
            device_identity=DeviceIdentity(**ident),
            os_info=OSInfo(**(os_info or {})),
            resource_utilization=ResourceUtilization(
                cpu_percent=(resources or {}).get("cpu_percent"),
                ram_used_percent=(resources or {}).get("ram_used_percent"),
                ram_available_gb=(resources or {}).get("ram_available_gb"),
                disk_c_free_gb=(resources or {}).get("disk_c_free_gb"),
                disk_d_free_gb=(resources or {}).get("disk_d_free_gb"),
            ),
            antivirus_status=AntivirusStatus(
                engine_name=str((av_posture or {}).get("engine_name") or "UNKNOWN"),
                enabled=(av_posture or {}).get("enabled"),
                real_time_protection=(av_posture or {}).get("real_time_protection"),
                definitions_age_hours=(av_posture or {}).get("definitions_age_hours"),
            ),
            firewall_status=FirewallStatus(
                engine_name=str((fw_posture or {}).get("engine_name") or "UNKNOWN"),
                enabled=(fw_posture or {}).get("enabled"),
                default_inbound_policy=(fw_posture or {}).get("default_inbound_policy", "UNKNOWN"),
            ),
            missing_features=list(missing_features or []),
        )
        out = rec.model_dump()
        out["data_quality_completeness"] = round(max(0.0, 1.0 - (len(rec.missing_features) * 0.1)), 3)
        return out


class EndpointAnomalyDetector:
    """Causal rolling/MAD/EWMA anomaly detector with warm-up and alert cooldown."""

    def __init__(self, warmup_samples: int = 8, window_size: int = 60, cooldown_s: float = 60.0, z_threshold: float = 3.5) -> None:
        self.warmup_samples = warmup_samples
        self.window_size = window_size
        self.cooldown_s = cooldown_s
        self.z_threshold = z_threshold
        self._series: dict[str, deque[float]] = {}
        self._ewma: dict[str, float] = {}
        self._last_alert_ts: dict[str, float] = {}

    def observe(self, metric_name: str, value: float | None, *, now_ts: float | None = None) -> dict[str, Any] | None:
        if value is None or not math.isfinite(float(value)):
            return None
        v = float(value)
        now = time.time() if now_ts is None else float(now_ts)
        buf = self._series.setdefault(metric_name, deque(maxlen=self.window_size))
        n_before = len(buf)
        prev_ewma = self._ewma.get(metric_name, v)
        self._ewma[metric_name] = 0.25 * v + 0.75 * prev_ewma

        anomaly: dict[str, Any] | None = None
        if n_before >= self.warmup_samples:
            med = statistics.median(buf)
            abs_devs = [abs(x - med) for x in buf]
            mad = statistics.median(abs_devs) or 1e-3
            robust_z = 0.6745 * (v - med) / mad
            if abs(robust_z) >= self.z_threshold:
                last_ts = self._last_alert_ts.get(metric_name, 0.0)
                if (now - last_ts) >= self.cooldown_s:
                    self._last_alert_ts[metric_name] = now
                    anomaly = {
                        "anomaly_id": f"EANO-{uuid.uuid4().hex[:8].upper()}",
                        "metric_name": metric_name,
                        "value": round(v, 3),
                        "baseline_median": round(med, 3),
                        "score": round(abs(robust_z), 3),
                        "severity": "MEDIUM" if abs(robust_z) < 5.0 else "HIGH",
                        "classification": "STATISTICAL_ANOMALY_NOT_CONFIRMED_THREAT",
                        "sample_count": n_before,
                        "baseline_confidence": round(min(1.0, n_before / float(self.window_size)), 2),
                        "detail": f"{metric_name}={v:.2f} deviated from causal median {med:.2f} (robust z={robust_z:.2f}, n={n_before}).",
                        "observed_ts": now,
                    }
        buf.append(v)
        return anomaly
