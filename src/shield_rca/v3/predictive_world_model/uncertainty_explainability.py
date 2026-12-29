"""TRINETRA v3.0 Phase 9.9E — Uncertainty, Conformal Prediction Intervals, Calibration,
State Delta Attribution, Distribution Shift & Robustness Stress Testing.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.stats import spearmanr
from sklearn.metrics import brier_score_loss

from shield_rca.network_state.state_schema import (
    GROUP_CONTINUOUS,
    GROUP_ENDPOINT_DERIVED,
    GROUP_MACRO_INDICATORS,
    GROUP_SHAPE,
    GROUP_TCP_FLAGS,
    STATE_FEATURE_NAMES,
)


def calibrate_prediction_intervals(
    val_abs_err: np.ndarray,
    test_abs_err: np.ndarray,
    *,
    levels: tuple[float, ...] = (0.80, 0.90, 0.95),
) -> list[dict[str, Any]]:
    """Split-conformal symmetric prediction intervals calibrated STRICTLY on validation residuals."""
    ve = np.asarray(val_abs_err, dtype=np.float64).reshape(-1)
    te = np.asarray(test_abs_err, dtype=np.float64).reshape(-1)
    out: list[dict[str, Any]] = []
    for lv in levels:
        q = float(np.quantile(ve, min(1.0, (len(ve) + 1) * lv / max(len(ve), 1))))
        cov = float(np.mean(te <= q))
        out.append({
            "nominal_coverage": lv,
            "empirical_coverage": round(cov, 4),
            "coverage_gap": round(cov - lv, 4),
            "interval_half_width": round(q, 6),
            "interval_full_width": round(2.0 * q, 6),
            "n_cal": int(len(ve)),
            "n_eval": int(len(te)),
        })
    return out


def compute_calibration_metrics(y_true: np.ndarray, probs: np.ndarray, *, n_bins: int = 10) -> dict[str, Any]:
    """Brier score + Expected Calibration Error (ECE) + reliability diagram bins."""
    yt = np.asarray(y_true, dtype=np.int64)
    pr = np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)
    if len(set(yt.tolist())) < 2:
        return {"status": "INSUFFICIENT_GROUND_TRUTH", "brier_score": None, "ece": None, "bins": []}
    brier = float(brier_score_loss(yt, pr))
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    bins_out = []
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        mask = (pr >= lo) & (pr < hi if i < n_bins - 1 else pr <= hi)
        cnt = int(mask.sum())
        if cnt == 0:
            continue
        acc = float(np.mean(yt[mask]))
        conf = float(np.mean(pr[mask]))
        ece += (cnt / len(yt)) * abs(acc - conf)
        bins_out.append({"bin_lo": round(float(lo), 2), "bin_hi": round(float(hi), 2), "count": cnt, "mean_pred": round(conf, 4), "empirical_rate": round(acc, 4)})
    return {
        "status": "CALIBRATION_EVALUATED",
        "brier_score": round(brier, 4),
        "ece": round(ece, 4),
        "n_samples": int(len(yt)),
        "bins": bins_out,
    }


def _group_ranges() -> list[tuple[str, int, int]]:
    c1 = len(GROUP_CONTINUOUS) * 5
    c2 = c1 + len(GROUP_TCP_FLAGS) * 4
    c3 = c2 + len(GROUP_SHAPE) * 2
    c4 = c3 + len(GROUP_ENDPOINT_DERIVED)
    c5 = c4 + len(GROUP_MACRO_INDICATORS)
    return [
        ("CONTINUOUS_TRAFFIC", 0, c1),
        ("TCP_FLAGS", c1, c2),
        ("SHAPE_DISTRIBUTION", c2, c3),
        ("ENDPOINT_DERIVED", c3, c4),
        ("MACRO_INDICATORS", c4, c5),
    ]


def compute_state_delta_attribution(
    current_state: np.ndarray,
    forecast_state: np.ndarray,
    *,
    feature_names: list[str] | None = None,
    top_k: int = 10,
) -> dict[str, Any]:
    """Explainable state-delta attribution over actual 280-D feature schema (causality_claimed=False)."""
    names = feature_names or list(STATE_FEATURE_NAMES)
    cur = np.asarray(current_state, dtype=np.float64)
    fut = np.asarray(forecast_state, dtype=np.float64)
    delta = fut - cur
    abs_delta = np.abs(delta)
    tot = float(np.sum(abs_delta)) or 1e-12
    order = np.argsort(-abs_delta)[:top_k]

    top_feats = [
        {
            "index": int(i),
            "feature": names[int(i)] if int(i) < len(names) else f"f{int(i)}",
            "current": round(float(cur[int(i)]), 4),
            "forecast": round(float(fut[int(i)]), 4),
            "delta": round(float(delta[int(i)]), 4),
            "share_pct": round(100.0 * float(abs_delta[int(i)]) / tot, 2),
        }
        for i in order
    ]
    groups = []
    if len(cur) == 280:
        for gname, st, en in _group_ranges():
            gsum = float(np.sum(abs_delta[st:en]))
            groups.append({"group": gname, "dims": en - st, "mean_abs_delta": round(float(np.mean(abs_delta[st:en])), 5), "share_pct": round(100.0 * gsum / tot, 2)})

    return {
        "total_abs_delta": round(tot, 4),
        "top_features": top_feats,
        "group_contributions": groups,
        "causality_claimed": False,
        "mitre_mapping_status": "SPECULATIVE_STATISTICAL_ONLY_NOT_CONFIRMED_ATTACK",
        "human_summary": f"Largest projected state shift in {top_feats[0]['feature']} (delta={top_feats[0]['delta']:+.3f}, {top_feats[0]['share_pct']}% share); statistical forecast only, not root-cause proof.",
    }


def compute_attribution_stability(delta_vec_a: np.ndarray, delta_vec_b: np.ndarray) -> dict[str, Any]:
    """Spearman rank stability of feature attribution magnitudes between two seeds or models."""
    a = np.abs(np.asarray(delta_vec_a, dtype=np.float64)).reshape(-1)
    b = np.abs(np.asarray(delta_vec_b, dtype=np.float64)).reshape(-1)
    if np.std(a) < 1e-12 or np.std(b) < 1e-12:
        return {"spearman_rho": None, "status": "CONSTANT_VECTOR"}
    rho, pval = spearmanr(a, b)
    return {"spearman_rho": round(float(rho), 4), "p_value": round(float(pval), 6), "status": "COMPUTED"}


def compute_distribution_shift_psi(ref: np.ndarray, cur: np.ndarray, *, bins: int = 10) -> dict[str, Any]:
    """Feature-wise PSI across matrix columns summarizing distribution shift honestly."""
    r_mat = np.asarray(ref, dtype=np.float64)
    c_mat = np.asarray(cur, dtype=np.float64)
    if r_mat.ndim == 1:
        r_mat, c_mat = r_mat[:, None], c_mat[:, None]
    psis = []
    high_shift_cols = 0
    for j in range(r_mat.shape[1]):
        rv, cv = r_mat[:, j], c_mat[:, j]
        edges = np.unique(np.percentile(rv, np.linspace(0, 100, bins + 1)))
        if len(edges) < 3:
            continue
        ep = np.maximum(np.histogram(rv, bins=edges)[0] / max(len(rv), 1), 1e-4)
        ap = np.maximum(np.histogram(cv, bins=edges)[0] / max(len(cv), 1), 1e-4)
        psi = float(np.sum((ap - ep) * np.log(ap / ep)))
        psis.append(psi)
        if psi >= 0.25:
            high_shift_cols += 1
    mean_psi = float(np.mean(psis)) if psis else 0.0
    max_psi = float(np.max(psis)) if psis else 0.0
    status = "SIGNIFICANT_SHIFT" if mean_psi >= 0.25 else ("MODERATE_SHIFT" if mean_psi >= 0.10 else "STABLE")
    return {
        "n_active_cols_checked": len(psis),
        "mean_psi": round(mean_psi, 4),
        "max_psi": round(max_psi, 4),
        "cols_significant_shift_gte_025": high_shift_cols,
        "shift_status": status,
    }
