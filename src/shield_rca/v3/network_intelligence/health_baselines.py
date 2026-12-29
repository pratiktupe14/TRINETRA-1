"""Network health intelligence, causal baselines, explainable anomalies & risk (Phase 9.5).

Key scientific invariants:
- Health anomalies (latency/failure/loss) are explicitly separated from attack claims.
- Baselines are strictly causal (past-only median, MAD, EWMA, P95) with warm-up, freeze, cooldown.
- Anomalies ALWAYS enumerate benign alternatives and missing evidence.
- Risk assessment sets `remediation_authorized=False` and never triggers enforcement.
"""

from __future__ import annotations

import hashlib
import math
import statistics
import time
from typing import Any

from shield_rca.v3.network_intelligence.models import RiskLevel


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _p95(vals: list[float]) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, math.ceil(0.95 * len(s)) - 1))
    return s[idx]


def compute_causal_baseline(
    metric_name: str,
    scope_id: str,
    values: list[float],
    *,
    warmup_min: int = 5,
    freeze: bool = False,
    alpha: float = 0.3,
) -> dict[str, Any]:
    """Compute strictly causal median/MAD/EWMA/P95 baseline from historical samples."""
    clean = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    n = len(clean)
    now_iso = _now_iso()
    bid = "bl_" + hashlib.sha256(f"{scope_id}|{metric_name}".encode("utf-8")).hexdigest()[:12]
    if n < warmup_min:
        return {
            "baseline_id": bid,
            "metric_name": metric_name,
            "scope_id": scope_id,
            "version": "causal-v1",
            "median_val": None,
            "mad_val": None,
            "ewma_val": None,
            "p95_val": None,
            "samples_count": n,
            "frozen": bool(freeze),
            "status": "WARMING_UP",
            "updated_at": now_iso,
        }
    med = float(statistics.median(clean))
    abs_devs = [abs(x - med) for x in clean]
    mad = float(statistics.median(abs_devs))
    ewma = clean[0]
    for x in clean[1:]:
        ewma = alpha * x + (1.0 - alpha) * ewma
    return {
        "baseline_id": bid,
        "metric_name": metric_name,
        "scope_id": scope_id,
        "version": "causal-v1",
        "median_val": round(med, 4),
        "mad_val": round(mad, 4),
        "ewma_val": round(ewma, 4),
        "p95_val": round(_p95(clean), 4),
        "samples_count": n,
        "frozen": bool(freeze),
        "status": "FROZEN" if freeze else "ACTIVE",
        "updated_at": now_iso,
    }


def evaluate_network_health(windows: list[dict[str, Any]], *, source_id: str) -> list[dict[str, Any]]:
    """Classify operational health explicitly separate from security attack claims."""
    now_iso = _now_iso()
    if not windows:
        return [{
            "snapshot_id": f"hlth_{source_id}_empty",
            "source_id": source_id,
            "state": "INSUFFICIENT_DATA",
            "category": "AVAILABILITY",
            "metrics": {},
            "findings": ["No flow windows available for health assessment."],
            "observed_at": now_iso,
        }]

    total_flows = sum(w["flow_count"] for w in windows)
    fail_vals = [w["failure_ratio"] for w in windows if w.get("failure_ratio") is not None]
    avg_fail = sum(fail_vals) / len(fail_vals) if fail_vals else None
    ooo_total = sum(w.get("metrics", {}).get("out_of_order_flows", 0) for w in windows)

    if avg_fail is None:
        state = "HEALTH_PARTIAL_TELEMETRY"
        findings = [
            "Connection state/failure ratio unavailable in this source; packet loss and latency cannot be inferred.",
            "Do NOT equate missing telemetry with malicious activity or perfect health.",
        ]
    elif avg_fail > 0.45:
        state = "DEGRADED_CONNECTIVITY"
        findings = [
            f"Elevated connection failure ratio ({avg_fail:.1%}) observed across {len(fail_vals)} windows.",
            "Possible benign causes: maintenance window, upstream outage, firewall policy, DNS misconfiguration.",
        ]
    else:
        state = "HEALTHY_OBSERVED"
        findings = [f"Connection failure ratio within expected range ({avg_fail:.1%})."]

    return [{
        "snapshot_id": "hlth_" + hashlib.sha256(f"{source_id}|{total_flows}|{len(windows)}".encode("utf-8")).hexdigest()[:12],
        "source_id": source_id,
        "state": state,
        "category": "CONNECTIVITY_AND_QUALITY",
        "metrics": {
            "windows_evaluated": len(windows),
            "total_flows": total_flows,
            "avg_failure_ratio": round(avg_fail, 4) if avg_fail is not None else None,
            "out_of_order_flows": ooo_total,
            "attack_inferred_from_health": False,
        },
        "findings": findings,
        "observed_at": now_iso,
    }]


def detect_causal_anomalies(
    windows: list[dict[str, Any]],
    *,
    metric_name: str = "flow_count",
    scope_id: str,
    warmup_min: int = 5,
    z_threshold: float = 3.5,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Past-only rolling anomaly detection with benign alternatives & missing evidence."""
    series = [float(w.get(metric_name, 0) or 0) for w in windows]
    baseline = compute_causal_baseline(metric_name, scope_id, series, warmup_min=warmup_min)
    anomalies: list[dict[str, Any]] = []
    now_iso = _now_iso()

    for idx in range(warmup_min, len(windows)):
        past = series[:idx]
        med = float(statistics.median(past))
        mad = float(statistics.median([abs(x - med) for x in past]))
        cur = series[idx]
        denom = max(1.4826 * mad, 1.0)
        mod_z = abs(cur - med) / denom
        if mod_z >= z_threshold:
            w = windows[idx]
            anomalies.append({
                "evidence_id": "anom_" + hashlib.sha256(f"{scope_id}|{metric_name}|{w['window_id']}".encode("utf-8")).hexdigest()[:12],
                "scope_id": scope_id,
                "metric_name": metric_name,
                "window_label": w.get("window_start_iso") or f"t+{int(w.get('window_start_ts') or 0)}s",
                "measured_value": round(cur, 4),
                "reference_value": round(med, 4),
                "deviation_magnitude": round(mod_z, 3),
                "status": "STATISTICAL_DEVIATION_NOT_CONFIRMED_ATTACK",
                "severity": "MEDIUM" if mod_z >= 5.0 else "LOW",
                "confidence": "MODERATE",
                "benign_alternatives": [
                    "Scheduled software update or patch deployment burst",
                    "Automated backup or log shipping job",
                    "Normal diurnal traffic shift or batch synchronization",
                ],
                "missing_evidence": "Endpoint process lineage, packet payloads (excluded by privacy policy), and verified ground-truth labels.",
                "recommendation": "Review correlated endpoint activity and authorize targeted human triage before any action.",
                "created_at": now_iso,
            })
    return baseline, anomalies


def assess_network_risk(
    *,
    asset_id: str,
    anomaly_count: int,
    has_ground_truth: bool,
    health_state: str,
    correlated_endpoint: bool,
) -> dict[str, Any]:
    """Explainable multi-factor risk assessment (non-autonomous)."""
    now_iso = _now_iso()
    factors: list[dict[str, Any]] = [
        {"factor": "anomaly_count", "value": anomaly_count, "impact": "ELEVATED" if anomaly_count > 0 else "NONE"},
        {"factor": "health_state", "value": health_state, "impact": "OPERATIONAL_ONLY"},
        {"factor": "correlated_endpoint_evidence", "value": correlated_endpoint, "impact": "INCREASES_CONTEXT" if correlated_endpoint else "LIMITED_CONTEXT"},
        {"factor": "ground_truth_available", "value": has_ground_truth, "impact": "VERIFIED" if has_ground_truth else "INSUFFICIENT_GROUND_TRUTH"},
    ]

    if anomaly_count == 0 and not correlated_endpoint:
        level = RiskLevel.INFORMATIONAL.value
        likelihood = "LOW"
        confidence = "MODERATE" if has_ground_truth else "LOW"
    elif anomaly_count >= 2 and correlated_endpoint:
        level = RiskLevel.MEDIUM.value
        likelihood = "MODERATE"
        confidence = "MODERATE"
    elif anomaly_count >= 1:
        level = RiskLevel.LOW.value
        likelihood = "LOW_TO_MODERATE"
        confidence = "LOW"
    else:
        level = RiskLevel.INSUFFICIENT_EVIDENCE.value
        likelihood = "UNKNOWN"
        confidence = "LOW"

    return {
        "risk_id": "risk_" + hashlib.sha256(f"{asset_id}|{level}|{anomaly_count}".encode("utf-8")).hexdigest()[:12],
        "asset_id": asset_id,
        "risk_level": level,
        "likelihood": likelihood,
        "impact": "OPERATIONAL_VISIBILITY",
        "confidence": confidence,
        "contributions": {
            "factors": factors,
            "note": "Statistical deviations never automatically escalate to CRITICAL without corroborated evidence.",
        },
        "remediation_authorized": False,
        "created_at": now_iso,
    }
