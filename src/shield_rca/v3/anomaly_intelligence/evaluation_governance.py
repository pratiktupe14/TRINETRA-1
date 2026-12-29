"""Stage 9.7D — Metrics, calibration, uncertainty, PSI drift, XAI, ensemble & shadow safety."""

from __future__ import annotations

import hashlib
import math
import time
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from shield_rca.v3.network_intelligence.scientific_validation import wilson_ci


def calibrate_threshold_percentile(val_scores: np.ndarray, *, percentile: float = 95.0) -> float:
    """Validation-only threshold selection (never touches final test partition!)."""
    if len(val_scores) == 0:
        return 0.0
    return round(float(np.percentile(val_scores, percentile)), 6)


def evaluate_anomaly_scores(y_true: np.ndarray | None, test_scores: np.ndarray, threshold: float) -> dict[str, Any]:
    """Compute exact metrics; refuses classification claims when positive/negative labels absent."""
    preds = (test_scores >= threshold).astype(int)
    base: dict[str, Any] = {
        "n_test": int(len(test_scores)),
        "threshold": round(float(threshold), 6),
        "alert_count": int(np.sum(preds)),
        "alert_rate": round(float(np.mean(preds)) if len(preds) else 0.0, 4),
        "score_mean": round(float(np.mean(test_scores)) if len(test_scores) else 0.0, 6),
        "score_p95": round(float(np.percentile(test_scores, 95)) if len(test_scores) else 0.0, 6),
    }
    if y_true is None or len(set(int(x) for x in y_true)) < 2:
        base["ground_truth_status"] = "INSUFFICIENT_GROUND_TRUTH"
        return base

    yt = np.asarray(y_true, dtype=int)
    tp = int(np.sum((yt == 1) & (preds == 1)))
    fp = int(np.sum((yt == 0) & (preds == 1)))
    tn = int(np.sum((yt == 0) & (preds == 0)))
    fn = int(np.sum((yt == 1) & (preds == 0)))
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    spec = tn / (tn + fp) if (tn + fp) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    base.update({
        "ground_truth_status": "LABELLED_EVALUATED",
        "TP": tp, "FP": fp, "TN": tn, "FN": fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "specificity": round(spec, 4),
        "fpr": round(fpr, 4),
        "balanced_accuracy": round(0.5 * (rec + spec), 4),
        "roc_auc": round(float(roc_auc_score(yt, test_scores)), 4),
        "pr_auc": round(float(average_precision_score(yt, test_scores)), 4),
        "recall_ci95": wilson_ci(tp, tp + fn),
        "specificity_ci95": wilson_ci(tn, tn + fp),
    })
    return base


def compute_psi(expected: np.ndarray, actual: np.ndarray, *, bins: int = 10) -> dict[str, Any]:
    """Population Stability Index (PSI) for distribution drift detection (not security incident!)."""
    if len(expected) < 10 or len(actual) < 10:
        return {"psi": 0.0, "shift_status": "INSUFFICIENT_SAMPLES"}
    qs = np.linspace(0, 100, bins + 1)
    edges = np.unique(np.percentile(expected, qs))
    if len(edges) < 3:
        return {"psi": 0.0, "shift_status": "CONSTANT_FEATURE"}
    e_cnt, _ = np.histogram(expected, bins=edges)
    a_cnt, _ = np.histogram(actual, bins=edges)
    e_pct = np.maximum(e_cnt / max(1, len(expected)), 1e-4)
    a_pct = np.maximum(a_cnt / max(1, len(actual)), 1e-4)
    psi = float(np.sum((a_pct - e_pct) * np.log(a_pct / e_pct)))
    status = "SIGNIFICANT_SHIFT" if psi >= 0.25 else ("MODERATE_SHIFT" if psi >= 0.10 else "STABLE")
    return {"psi": round(psi, 4), "shift_status": status}


def explain_reconstruction_error(feature_names: list[str], x_obs: np.ndarray, err_vec: np.ndarray, *, model_id: str) -> dict[str, Any]:
    """Per-feature reconstruction contribution explanation (correlation != causation!)."""
    tot = float(np.sum(err_vec)) or 1e-9
    order = np.argsort(-err_vec)[:5]
    contribs = [
        {"feature": feature_names[int(i)], "observed": round(float(x_obs[int(i)]), 4), "error": round(float(err_vec[int(i)]), 4), "share": round(float(err_vec[int(i)] / tot), 4)}
        for i in order
    ]
    return {
        "model_id": model_id,
        "top_contributions": contribs,
        "causality_claimed": False,
        "benign_alternatives": ["Routine burst or batch job", "Benign configuration change", "Dataset shift"],
        "limitations": "Feature attribution indicates statistical reconstruction residual, not root-cause proof.",
    }


def ensemble_normalize_and_average(score_map: dict[str, np.ndarray]) -> np.ndarray:
    """M11: Governed rank/z-normalized average across compatible same-domain scores."""
    mats = []
    for arr in score_map.values():
        mu = float(np.mean(arr))
        sd = float(np.std(arr)) or 1.0
        mats.append((arr - mu) / sd)
    return np.mean(np.stack(mats, axis=0), axis=0).astype(np.float32)


def build_ai_advisory(*, model_id: str, domain: str, score: float, threshold: float, explanation: dict[str, Any]) -> dict[str, Any]:
    """Advisory-only CyberHeal handoff; zero remediation or production model mutation."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    aid = "aiadv_" + hashlib.sha256(f"{model_id}|{domain}|{score}|{now}".encode()).hexdigest()[:12]
    return {
        "advisory_id": aid,
        "model_id": model_id,
        "domain": domain,
        "severity": "MEDIUM" if score >= threshold * 1.5 else "LOW",
        "guardian_required": True,
        "remediation_authorized": False,
        "host_execution_enabled": False,
        "production_model_modified": False,
        "explanation": explanation,
        "created_at": now,
    }
