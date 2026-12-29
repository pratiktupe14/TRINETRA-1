"""TRINETRA v3.0 Phase 9.9E — Ensembles, Predictive Digital Twin, Incident & CyberHeal Bridges.

Maintains strict invariants:
- All model outputs enter Incident Intelligence as evidence_class='PREDICTED' (never OBSERVED).
- Zero circular amplification; zero production promotion; zero automated remediation.
- Reuses canonical 14 CyberHeal roles from Phase 9.8 config.
"""

from __future__ import annotations

import hashlib
import time
from typing import Any

import numpy as np

from shield_rca.v3.incident_intelligence.config import (
    AUTO_RETRAIN_ENABLED,
    CYBERHEAL_14_ROLES,
    GUARDIAN_REQUIRED,
    HOST_EXECUTION_ENABLED,
    REMEDIATION_AUTHORIZED,
    ACCOUNT_MUTATION_ENABLED,
)
from shield_rca.v3.incident_intelligence.correlation_engine import correlate_events
from shield_rca.v3.incident_intelligence.evidence_contracts import normalize_event


def fit_val_weighted_ensemble(val_preds: dict[str, np.ndarray], val_true: np.ndarray) -> dict[str, float]:
    """Inverse-MAE normalized ensemble weights computed STRICTLY on validation partition."""
    inv: dict[str, float] = {}
    for name, vp in val_preds.items():
        mae = float(np.mean(np.abs(val_true - vp)))
        inv[name] = 1.0 / max(mae, 1e-6)
    tot = sum(inv.values()) or 1.0
    return {k: round(v / tot, 4) for k, v in inv.items()}


def apply_ensemble(preds: dict[str, np.ndarray], weights: dict[str, float]) -> np.ndarray:
    acc = None
    wsum = 0.0
    for name, w in weights.items():
        if name not in preds or w <= 0:
            continue
        p = np.asarray(preds[name], dtype=np.float64)
        acc = (w * p) if acc is None else (acc + w * p)
        wsum += w
    return (acc / max(wsum, 1e-9)).astype(np.float32)


def compute_model_disagreement(preds: dict[str, np.ndarray]) -> np.ndarray:
    """Per-sample L2 disagreement (std across models) — uncertainty indicator, not calibrated risk."""
    stack = np.stack([np.asarray(v, dtype=np.float64) for v in preds.values()], axis=0)
    return np.mean(np.std(stack, axis=0), axis=-1).astype(np.float32)


def build_predictive_digital_twin_snapshot(
    *,
    session_id: str,
    issuance_step: int,
    horizon_steps: int,
    observed_risk: float,
    predicted_risk: float,
    uncertainty: float,
    disagreement: float,
    model_id: str,
    attribution_summary: str,
) -> dict[str, Any]:
    """Versioned Predictive Digital Twin separating OBSERVED vs PREDICTED timelines strictly."""
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    sid = "ptwin_" + hashlib.sha256(f"{session_id}|{issuance_step}|K{horizon_steps}|{model_id}".encode()).hexdigest()[:14]
    return {
        "twin_snapshot_id": sid,
        "schema_version": "predictive-twin-v3.9e",
        "session_id": session_id,
        "model_id": model_id,
        "issuance_step": int(issuance_step),
        "target_step": int(issuance_step + horizon_steps),
        "forecast_horizon_steps": int(horizon_steps),
        "observed_timeline": {"step": int(issuance_step), "risk_score": round(float(observed_risk), 5), "evidence_class": "OBSERVED"},
        "predicted_timeline": {"step": int(issuance_step + horizon_steps), "risk_score": round(float(predicted_risk), 5), "risk_delta": round(float(predicted_risk - observed_risk), 5), "evidence_class": "PREDICTED"},
        "uncertainty": round(float(uncertainty), 5),
        "model_disagreement": round(float(disagreement), 5),
        "explanation": attribution_summary[:280],
        "research_only": True,
        "captured_at_utc": ts,
    }


def validate_incident_bridge_hard_negatives() -> dict[str, Any]:
    """Verify PREDICTED world model outputs never become OBSERVED & Phase 9.8 guard passes hard negatives."""
    t0 = 1766900000.0
    ev_pred = normalize_event({"source_domain": "AI_ANOMALY", "source_event_id": "wm_1", "observed_at": t0, "entities": ["h1"], "evidence_class": "PREDICTED", "severity": "MEDIUM", "confidence": 0.65, "summary": "Forecast risk delta"})
    ev_healthy = normalize_event({"source_domain": "SYSTEM_HEALTH", "source_event_id": "sh_1", "observed_at": t0 + 10, "entities": ["h1"], "evidence_class": "OBSERVED", "severity": "LOW", "confidence": 0.9, "attributes": {"status": "HEALTHY"}, "summary": "Replica healthy"})
    ev_ep = normalize_event({"source_domain": "ENDPOINT", "source_event_id": "ep_1", "observed_at": t0 + 15, "entities": ["h1"], "evidence_class": "OBSERVED", "severity": "HIGH", "confidence": 0.88, "summary": "Observed CPU spike"})
    ev_app = normalize_event({"source_domain": "APPLICATION", "source_event_id": "ap_1", "observed_at": t0 + 30, "entities": ["h1"], "evidence_class": "OBSERVED", "severity": "HIGH", "confidence": 0.86, "summary": "Observed latency spike"})
    corrs = correlate_events([ev_pred, ev_healthy, ev_ep, ev_app], window_key="5m")
    by_pair = {frozenset((c["evidence_a_id"], c["evidence_b_id"])): c["outcome"] for c in corrs}
    return {
        "predicted_class_preserved": ev_pred.evidence_class == "PREDICTED",
        "hard_negative_pred_vs_healthy": by_pair.get(frozenset((ev_pred.evidence_id, ev_healthy.evidence_id))),
        "legitimate_ep_vs_app": by_pair.get(frozenset((ev_ep.evidence_id, ev_app.evidence_id))),
        "passed": (
            ev_pred.evidence_class == "PREDICTED"
            and by_pair.get(frozenset((ev_pred.evidence_id, ev_healthy.evidence_id))) == "CONFLICTING_EVIDENCE"
            and by_pair.get(frozenset((ev_ep.evidence_id, ev_app.evidence_id))) == "CORRELATED"
        ),
    }


def build_cyberheal_forecast_advisory(warning: dict[str, Any], attribution: dict[str, Any]) -> dict[str, Any]:
    """Advisory-only packet mapped to existing 14 canonical CyberHeal roles (no remediation authority!)."""
    aid = "chadv_" + hashlib.sha256(f"{warning['warning_id']}|{warning['model_id']}".encode()).hexdigest()[:12]
    return {
        "advisory_id": aid,
        "warning_id": warning["warning_id"],
        "model_id": warning["model_id"],
        "forecast_horizon_steps": warning["forecast_horizon_steps"],
        "predicted_risk": warning["risk_score"],
        "uncertainty": warning["uncertainty"],
        "evidence_class": "PREDICTED",
        "explanation": attribution.get("human_summary", ""),
        "canonical_roles_count": len(CYBERHEAL_14_ROLES),
        "recommended_defensive_review": "Inspect authorized telemetry before escalating; do NOT act solely on forecast score.",
        "required_verification": "Independent OBSERVED telemetry corroboration required.",
        "rollback_considerations": "Advisory-only; zero automated changes executed.",
        "guardian_required": GUARDIAN_REQUIRED,
        "remediation_authorized": REMEDIATION_AUTHORIZED,
        "host_execution_enabled": HOST_EXECUTION_ENABLED,
        "account_mutation_enabled": ACCOUNT_MUTATION_ENABLED,
        "auto_retrain_enabled": AUTO_RETRAIN_ENABLED,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
