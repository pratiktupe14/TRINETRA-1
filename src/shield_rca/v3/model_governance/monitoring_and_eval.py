"""Statistical Drift Monitoring, Metrics, Calibration, OOD, Champion-Challenger & Explainability."""

from __future__ import annotations

import json
import math
from typing import Any

import numpy as np
from scipy.spatial.distance import jensenshannon
from scipy.stats import ks_2samp, wasserstein_distance
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from .config import P99_ROOT, DriftType, OodStatus
from .models import DriftReport


def compute_psi(ref: np.ndarray, cur: np.ndarray, bins: int = 10) -> float:
    r = np.asarray(ref, dtype=np.float64)
    c = np.asarray(cur, dtype=np.float64)
    r = r[np.isfinite(r)]
    c = c[np.isfinite(c)]
    if len(r) < 10 or len(c) < 10 or np.std(r) == 0.0:
        return 0.0
    edges = np.quantile(r, np.linspace(0.0, 1.0, bins + 1))
    edges = np.unique(edges)
    if len(edges) < 2:
        return 0.0
    edges[0] = -np.inf
    edges[-1] = np.inf
    rp = np.clip(np.histogram(r, bins=edges)[0] / len(r), 1e-6, 1.0)
    cp = np.clip(np.histogram(c, bins=edges)[0] / len(c), 1e-6, 1.0)
    return float(np.sum((cp - rp) * np.log(cp / rp)))


def monitor_drift(
    *,
    report_id: str,
    model_id: str,
    X_ref: np.ndarray,
    X_cur: np.ndarray,
    reference_period: str = "train_split",
    evaluation_period: str = "eval_split",
    pred_ref: np.ndarray | None = None,
    pred_cur: np.ndarray | None = None,
    err_ref: np.ndarray | None = None,
    err_cur: np.ndarray | None = None,
    labels_available: bool = False,
    min_samples: int = 25,
) -> DriftReport:
    """Bounded statistical drift monitor distinguishing data, prediction, performance & concept drift."""
    xr = np.asarray(X_ref, dtype=np.float64)
    xc = np.asarray(X_cur, dtype=np.float64)
    if xr.ndim == 1:
        xr = xr.reshape(-1, 1)
    if xc.ndim == 1:
        xc = xc.reshape(-1, 1)
    if xr.shape[0] < min_samples or xc.shape[0] < min_samples:
        return DriftReport(
            report_id=report_id, model_id=model_id, drift_type=DriftType.INSUFFICIENT_GROUND_TRUTH,
            reference_period=reference_period, evaluation_period=evaluation_period,
            n_reference=int(xr.shape[0]), n_evaluation=int(xc.shape[0]),
            effect_size_note=f"Below minimum sample size ({min_samples})",
        )
    n_cols = min(xr.shape[1], xc.shape[1], 32)
    psis: list[float] = []
    jss: list[float] = []
    wass: list[float] = []
    kss: list[float] = []
    pvals: list[float] = []
    for j in range(n_cols):
        rj = xr[:, j]
        cj = xc[:, j]
        rj_f = rj[np.isfinite(rj)]
        cj_f = cj[np.isfinite(cj)]
        if len(rj_f) < 10 or len(cj_f) < 10:
            continue
        psis.append(compute_psi(rj_f, cj_f))
        wass.append(float(wasserstein_distance(rj_f, cj_f)))
        ks_res = ks_2samp(rj_f, cj_f)
        kss.append(float(ks_res.statistic))
        pvals.append(float(ks_res.pvalue))
        lo = min(float(rj_f.min()), float(cj_f.min()))
        hi = max(float(rj_f.max()), float(cj_f.max()))
        if hi > lo:
            h1 = np.histogram(rj_f, bins=10, range=(lo, hi))[0] + 1e-6
            h2 = np.histogram(cj_f, bins=10, range=(lo, hi))[0] + 1e-6
            jss.append(float(jensenshannon(h1 / h1.sum(), h2 / h2.sum())))
    psi_mean = float(np.mean(psis)) if psis else 0.0
    psi_max = float(np.max(psis)) if psis else 0.0
    js_mean = float(np.mean(jss)) if jss else 0.0
    wass_mean = float(np.mean(wass)) if wass else 0.0
    ks_max = float(np.max(kss)) if kss else 0.0
    miss_ref = float(np.isnan(xr[:, :n_cols]).mean())
    miss_cur = float(np.isnan(xc[:, :n_cols]).mean())
    miss_delta = miss_cur - miss_ref
    pred_psi = compute_psi(pred_ref, pred_cur) if (pred_ref is not None and pred_cur is not None) else None
    err_delta = float(np.mean(err_cur) - np.mean(err_ref)) if (err_ref is not None and err_cur is not None) else None
    bonf = 0.05 / max(1, len(pvals))
    sig_bonf = sum(1 for p in pvals if p < bonf)

    # Honest drift classification (unlabelled feature shift NEVER establishes concept drift!)
    if err_delta is not None and labels_available and err_delta > 0.15 and psi_mean >= 0.2:
        dt = DriftType.POSSIBLE_CONCEPT_DRIFT
    elif err_delta is not None and labels_available and err_delta > 0.10:
        dt = DriftType.PERFORMANCE_DRIFT
    elif pred_psi is not None and pred_psi >= 0.25 and psi_mean < 0.2:
        dt = DriftType.PREDICTION_DRIFT
    elif psi_mean >= 0.20 or psi_max >= 0.35 or abs(miss_delta) >= 0.10:
        dt = DriftType.DATA_DRIFT
    elif not labels_available and psi_mean >= 0.10:
        dt = DriftType.INSUFFICIENT_GROUND_TRUTH
    else:
        dt = DriftType.NO_SIGNIFICANT_DRIFT

    return DriftReport(
        report_id=report_id, model_id=model_id, drift_type=dt,
        reference_period=reference_period, evaluation_period=evaluation_period,
        n_reference=int(xr.shape[0]), n_evaluation=int(xc.shape[0]),
        psi_mean=round(psi_mean, 4), psi_max=round(psi_max, 4),
        js_divergence_mean=round(js_mean, 4), wasserstein_mean=round(wass_mean, 4),
        ks_stat_max=round(ks_max, 4), missingness_delta=round(miss_delta, 4),
        prediction_drift_psi=round(pred_psi, 4) if pred_psi is not None else None,
        residual_error_delta=round(err_delta, 4) if err_delta is not None else None,
        bonferroni_alpha=round(bonf, 6),
        effect_size_note=f"bonferroni_sig={sig_bonf}/{len(pvals)}; concept_drift_requires_labels=True",
    )


def compute_forecast_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_persist: np.ndarray,
    *,
    train_naive_mae: float | None = None,
    y_ridge: np.ndarray | None = None,
    temporal_unit: str = "relative_window_step",
) -> dict[str, Any]:
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_pred, dtype=np.float64)
    yb = np.asarray(y_persist, dtype=np.float64)
    mae = float(np.mean(np.abs(yp - yt)))
    rmse = float(np.sqrt(np.mean((yp - yt) ** 2)))
    p_mae = float(np.mean(np.abs(yb - yt)))
    scale = float(train_naive_mae) if (train_naive_mae and train_naive_mae > 1e-12) else max(p_mae, 1e-12)
    mase = mae / scale
    skill_persist = (1.0 - mae / max(p_mae, 1e-12)) * 100.0
    skill_ridge = None
    if y_ridge is not None:
        r_mae = float(np.mean(np.abs(np.asarray(y_ridge, dtype=np.float64) - yt)))
        skill_ridge = (1.0 - mae / max(r_mae, 1e-12)) * 100.0
    return {
        "mae": round(mae, 6),
        "rmse": round(rmse, 6),
        "persistence_mae": round(p_mae, 6),
        "mase": round(mase, 4),
        "relative_mae": round(mae / max(p_mae, 1e-12), 4),
        "persistence_skill_pct": round(skill_persist, 2),
        "ridge_skill_pct": round(skill_ridge, 2) if skill_ridge is not None else None,
        "temporal_unit": temporal_unit,
    }


def compute_ece(probs: np.ndarray, y_true: np.ndarray, n_bins: int = 10) -> tuple[float, list[dict[str, Any]]]:
    p = np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)
    y = np.asarray(y_true, dtype=np.float64)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    bins_out: list[dict[str, Any]] = []
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        mask = (p >= lo) & (p <= hi if i == n_bins - 1 else p < hi)
        cnt = int(mask.sum())
        if cnt == 0:
            continue
        mp = float(p[mask].mean())
        er = float(y[mask].mean())
        ece += (cnt / len(y)) * abs(mp - er)
        bins_out.append({"bin_lo": round(lo, 2), "bin_hi": round(hi, 2), "count": cnt, "mean_pred": round(mp, 4), "empirical_rate": round(er, 4)})
    return float(ece), bins_out


def compute_classification_metrics(y_true: np.ndarray, probs: np.ndarray, threshold: float = 0.5) -> dict[str, Any]:
    yt = np.asarray(y_true, dtype=int)
    pr = np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)
    if len(np.unique(yt)) < 2:
        return {"status": "INSUFFICIENT_LABELS", "reason": "single_class_present"}
    yhat = (pr >= threshold).astype(int)
    ece, _ = compute_ece(pr, yt)
    fp = int(np.sum((yhat == 1) & (yt == 0)))
    tn = int(np.sum((yhat == 0) & (yt == 0)))
    fn = int(np.sum((yhat == 0) & (yt == 1)))
    tp = int(np.sum((yhat == 1) & (yt == 1)))
    return {
        "status": "EVALUATED",
        "precision": round(float(precision_score(yt, yhat, zero_division=0)), 4),
        "recall": round(float(recall_score(yt, yhat, zero_division=0)), 4),
        "f1": round(float(f1_score(yt, yhat, zero_division=0)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(yt, yhat)), 4),
        "specificity": round(tn / max(1, tn + fp), 4),
        "fpr": round(fp / max(1, fp + tn), 4),
        "fnr": round(fn / max(1, fn + tp), 4),
        "roc_auc": round(float(roc_auc_score(yt, pr)), 4),
        "pr_auc": round(float(average_precision_score(yt, pr)), 4),
        "brier": round(float(brier_score_loss(yt, pr)), 4),
        "ece": round(ece, 4),
    }


def evaluate_early_warnings(
    episodes: list[tuple[int, int]],
    warning_steps: list[int],
    *,
    max_lead_steps: int = 10,
    total_steps: int = 100,
    temporal_unit: str = "relative_window_step",
) -> dict[str, Any]:
    """Episode-level warning metrics preserving exact temporal units."""
    matched_w: set[int] = set()
    early = 0
    late = 0
    missed = 0
    leads: list[int] = []
    for start, end in episodes:
        pre = [w for w in warning_steps if start - max_lead_steps <= w < start]
        during = [w for w in warning_steps if start <= w <= end]
        if pre:
            early += 1
            best = max(pre)
            leads.append(start - best)
            matched_w.update(pre)
        elif during:
            late += 1
            matched_w.update(during)
        else:
            missed += 1
    unmatched = [w for w in warning_steps if w not in matched_w]
    return {
        "episodes_total": len(episodes),
        "episode_recall": round(early / max(1, len(episodes)), 4),
        "early_warnings": early,
        "late_warnings": late,
        "missed_episodes": missed,
        "unmatched_warnings": len(unmatched),
        "mean_lead_time": round(float(np.mean(leads)), 2) if leads else None,
        "false_warnings_per_100_steps": round(len(unmatched) * 100.0 / max(1, total_steps), 2),
        "temporal_unit": temporal_unit,
    }


def run_calibration_experiment(
    cal_probs: np.ndarray,
    cal_y: np.ndarray,
    test_probs: np.ndarray,
    test_y: np.ndarray,
    *,
    cal_residuals: np.ndarray | None = None,
    test_residuals: np.ndarray | None = None,
    alpha: float = 0.10,
) -> dict[str, Any]:
    """Strict calibration split isolation: calibrators NEVER fit on test_probs/test_y."""
    cp = np.clip(np.asarray(cal_probs, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    cy = np.asarray(cal_y, dtype=int)
    tp = np.clip(np.asarray(test_probs, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    ty = np.asarray(test_y, dtype=int)

    raw_ece, raw_bins = compute_ece(tp, ty)
    raw_brier = float(brier_score_loss(ty, tp))

    # Logistic (Platt) calibration in logit space
    cal_logit = np.log(cp / (1.0 - cp)).reshape(-1, 1)
    test_logit = np.log(tp / (1.0 - tp)).reshape(-1, 1)
    lr = LogisticRegression(C=1.0).fit(cal_logit, cy)
    platt_tp = lr.predict_proba(test_logit)[:, 1]
    platt_ece, platt_bins = compute_ece(platt_tp, ty)
    platt_brier = float(brier_score_loss(ty, platt_tp))

    # Isotonic calibration
    iso = IsotonicRegression(out_of_bounds="clip").fit(cp, cy)
    iso_tp = iso.predict(tp)
    iso_ece, _ = compute_ece(iso_tp, ty)
    iso_brier = float(brier_score_loss(ty, iso_tp))

    # Split conformal interval coverage
    conformal: dict[str, Any] = {"status": "NOT_PROVIDED"}
    if cal_residuals is not None and test_residuals is not None:
        cr = np.abs(np.asarray(cal_residuals, dtype=np.float64))
        tr = np.abs(np.asarray(test_residuals, dtype=np.float64))
        q = float(np.quantile(cr, min(1.0, (1.0 - alpha) * (1.0 + 1.0 / max(1, len(cr))))))
        cov = float(np.mean(tr <= q))
        conformal = {
            "status": "EVALUATED",
            "target_coverage": round(1.0 - alpha, 2),
            "empirical_coverage": round(cov, 4),
            "interval_half_width": round(q, 4),
            "fit_on_test": False,
        }

    return {
        "fit_on_test": False,
        "raw": {"brier": round(raw_brier, 4), "ece": round(raw_ece, 4), "bins": raw_bins},
        "logistic_platt": {"brier": round(platt_brier, 4), "ece": round(platt_ece, 4), "bins": platt_bins},
        "isotonic": {"brier": round(iso_brier, 4), "ece": round(iso_ece, 4)},
        "conformal": conformal,
    }


def assess_ood_and_abstention(
    X_ref: np.ndarray,
    X_eval: np.ndarray,
    errors: np.ndarray | None = None,
    *,
    expected_dim: int | None = None,
) -> dict[str, Any]:
    """OOD assessment with explicit evaluated / rejected / abstained counts (no silent exclusion)."""
    xr = np.asarray(X_ref, dtype=np.float64)
    xe = np.asarray(X_eval, dtype=np.float64)
    if expected_dim is not None and xe.shape[1] != expected_dim:
        return {"status": OodStatus.INCOMPATIBLE_FEATURE_SPACE.value, "evaluated": 0, "rejected": int(xe.shape[0]), "abstained": 0}
    if xr.shape[0] < 10 or xe.shape[0] < 1:
        return {"status": OodStatus.INSUFFICIENT_EVIDENCE.value, "evaluated": 0, "rejected": 0, "abstained": int(xe.shape[0])}
    mu = xr.mean(axis=0)
    sd = np.where(xr.std(axis=0) == 0.0, 1.0, xr.std(axis=0))
    z_abs = np.abs((xe - mu) / sd)
    # Use RMS standardized distance across features (avoids false positives from max-over-d multiplicity)
    z_rms = np.sqrt(np.mean(z_abs ** 2, axis=1))
    abstain_mask = z_rms > 2.8
    shift_frac = float(np.mean(z_rms > 1.8))
    if float(np.mean(abstain_mask)) >= 0.25:
        status = OodStatus.OUT_OF_DISTRIBUTION
    elif shift_frac >= 0.15:
        status = OodStatus.POSSIBLE_SHIFT
    else:
        status = OodStatus.IN_DISTRIBUTION
    out: dict[str, Any] = {
        "status": status.value,
        "evaluated": int(xe.shape[0]),
        "rejected": 0,
        "abstained": int(abstain_mask.sum()),
        "coverage_pct": round((1.0 - float(abstain_mask.mean())) * 100.0, 2),
        "shift_fraction": round(shift_frac, 4),
    }
    if errors is not None and len(errors) == len(xe):
        er = np.asarray(errors, dtype=np.float64)
        out["all_sample_mae"] = round(float(er.mean()), 4)
        out["retained_sample_mae"] = round(float(er[~abstain_mask].mean()), 4) if (~abstain_mask).any() else None
    return out


def compare_champion_challenger(
    candidates: list[dict[str, Any]],
    *,
    primary_metric: str = "mae",
    tie_eps: float = 1e-4,
    lower_is_better: bool = True,
) -> dict[str, Any]:
    """Fair comparison on aligned metrics; returns TIE or INSUFFICIENT_EVIDENCE when inconclusive."""
    valid = [c for c in candidates if c.get(primary_metric) is not None and math.isfinite(float(c[primary_metric]))]
    if len(valid) < 2:
        return {"decision": "INSUFFICIENT_EVIDENCE", "champion": None, "ranking": valid}
    ranked = sorted(valid, key=lambda c: float(c[primary_metric]), reverse=not lower_is_better)
    best, second = ranked[0], ranked[1]
    diff = abs(float(best[primary_metric]) - float(second[primary_metric]))
    if diff <= tie_eps:
        return {"decision": "TIE", "champion": None, "gap": round(diff, 6), "ranking": ranked}
    return {"decision": "RESEARCH_CHAMPION_SELECTED", "champion": best["model_id"], "runner_up": second["model_id"], "gap": round(diff, 6), "ranking": ranked}


def evaluate_ensembles(
    y_true: np.ndarray,
    val_preds: dict[str, np.ndarray],
    val_y: np.ndarray,
    test_preds: dict[str, np.ndarray],
    persist_pred: np.ndarray,
) -> dict[str, Any]:
    """Compare uniform, validation-weighted (inverse MAE), and conservative baseline fallback."""
    names = sorted(test_preds.keys())
    if not names:
        return {"status": "INSUFFICIENT_EVIDENCE"}
    # Uniform
    u_pred = np.mean([np.asarray(test_preds[n], dtype=np.float64) for n in names], axis=0)
    # Validation-weighted inverse MAE (strictly fit on val_preds / val_y)
    maes = {n: max(1e-6, float(np.mean(np.abs(np.asarray(val_preds[n]) - val_y)))) for n in names}
    inv = {n: 1.0 / maes[n] for n in names}
    s_inv = sum(inv.values())
    w = {n: inv[n] / s_inv for n in names}
    w_pred = sum(w[n] * np.asarray(test_preds[n], dtype=np.float64) for n in names)
    return {
        "weights_fit_on": "validation_only",
        "weights": {k: round(v, 4) for k, v in w.items()},
        "uniform": compute_forecast_metrics(y_true, u_pred, persist_pred),
        "val_weighted": compute_forecast_metrics(y_true, w_pred, persist_pred),
        "persistence_fallback": compute_forecast_metrics(y_true, persist_pred, persist_pred),
    }


def explain_forecast_delta(x_cur: np.ndarray, y_pred: np.ndarray, y_true: np.ndarray | None = None, top_k: int = 8) -> dict[str, Any]:
    """Bounded state-delta & forecast-error attribution (association only, NOT causality)."""
    xc = np.asarray(x_cur, dtype=np.float64).ravel()
    yp = np.asarray(y_pred, dtype=np.float64).ravel()
    delta = yp - xc
    idx = np.argsort(-np.abs(delta))[:top_k]
    top_delta = [{"feature_idx": int(i), "delta": round(float(delta[i]), 5)} for i in idx]
    top_err: list[dict[str, Any]] = []
    if y_true is not None:
        yt = np.asarray(y_true, dtype=np.float64).ravel()
        err = np.abs(yp - yt)
        eidx = np.argsort(-err)[:top_k]
        top_err = [{"feature_idx": int(i), "abs_error": round(float(err[i]), 5)} for i in eidx]
    return {
        "method": "state_delta_and_error_attribution",
        "causal_claim": False,
        "top_state_deltas": top_delta,
        "top_forecast_errors": top_err,
    }


def load_phase9_9_historical_reproduction() -> dict[str, Any]:
    """Load exact saved historical Phase 9.9 metrics (never falsely labeled untouched holdouts)."""
    out: dict[str, Any] = {"partition_status": "HISTORICAL_PREVIOUSLY_EXAMINED"}
    try:
        d9 = json.loads((P99_ROOT / "phase9_9D/manifests/phase9_9d_results.json").read_text(encoding="utf-8"))
        out["ridge_aligned"] = [
            {"horizon": r.get("horizon"), "mae": r.get("mae"), "persistence_mae": r.get("persistence_mae"), "improvement_pct": r.get("improvement_vs_persistence_mae_pct")}
            for r in d9.get("baselines_aligned", [])
            if "Ridge" in str(r.get("model", ""))
        ]
    except Exception as exc:
        out["ridge_error"] = str(exc)
    try:
        e9 = json.loads((P99_ROOT / "phase9_9E/manifests/phase9_9e_results.json").read_text(encoding="utf-8"))
        out["ensemble_samples"] = e9.get("ensemble_results", [])[:8] if isinstance(e9.get("ensemble_results"), list) else []
        cal = e9.get("calibration_fri_ddos_k10", {})
        out["warning_calibration_fri_ddos_k10"] = {"brier": cal.get("brier_score"), "ece": cal.get("ece"), "n_samples": cal.get("n_samples")}
    except Exception as exc:
        out["ensemble_error"] = str(exc)
    try:
        e1 = json.loads((P99_ROOT / "phase9_9E_1/phase9_9e1_reconciliation.json").read_text(encoding="utf-8"))
        out["reconciled_classifications"] = e1.get("revised_classifications", {})
    except Exception as exc:
        out["e1_error"] = str(exc)
    return out
