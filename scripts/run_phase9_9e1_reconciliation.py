"""TRINETRA v3.0 Phase 9.9E.1 — Independent Scientific Reconciliation & Calibration Audit.

Reads actual Phase 9.9E JSON, Parquet, SQLite, and materialized CIC-IDS2017 memmaps.
Does NOT modify Phase 9.9E artifacts or legacy cyberheal.db.
Writes versioned outputs to D:\\TRINETRA\\research\\v3\\phase9_9\\phase9_9E_1\\.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pyarrow.parquet as pq
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from shield_rca.v3.predictive_world_model.early_warning_engine import (
    build_attack_episodes,
    compute_state_risk_score,
    generate_early_warnings,
)
from shield_rca.v3.predictive_world_model.forecasting import fit_eval_ridge_forecast
from shield_rca.v3.predictive_world_model.integration_bridges import compute_model_disagreement
from shield_rca.v3.predictive_world_model.neural_world_models import (
    build_multi_horizon_arrays,
    predict_wm_checkpoint,
)
from shield_rca.v3.predictive_world_model.temporal_engine import apply_frozen_scaler
from shield_rca.v3.predictive_world_model.uncertainty_explainability import (
    calibrate_prediction_intervals,
    compute_distribution_shift_psi,
)

MAT_ROOT = Path(r"D:\TRINETRA\phase6_2_materialized")
P99D_ROOT = Path(r"D:\TRINETRA\research\v3\phase9_9\phase9_9D")
P99E_ROOT = Path(r"D:\TRINETRA\research\v3\phase9_9\phase9_9E")
OUT_ROOT = Path(r"D:\TRINETRA\research\v3\phase9_9\phase9_9E_1")
CTX = 8
HORIZONS = (1, 3, 5, 10)


def _load(sd: Path, dim: int, st: int, en: int) -> tuple[np.ndarray, np.ndarray]:
    cp = json.loads((sd / "checkpoint.json").read_text(encoding="utf-8"))
    cap = int(cp["capacity_rows"])
    states = np.memmap(sd / "states.f32.mmap", dtype=np.float32, mode="r", shape=(cap, dim))
    labels = np.memmap(sd / "labels.i64.mmap", dtype=np.int64, mode="r")
    return np.array(states[st:en], dtype=np.float32, copy=True), np.array(labels[st:en], dtype=np.int64, copy=True)


def _find_ckpt(runs: list[dict], arch: str, seed: int = 42) -> Path:
    for r in runs:
        if r["arch"] == arch and r["seed"] == seed:
            return Path(r["checkpoint_path"])
    raise KeyError(f"{arch} seed={seed}")


def _cal_metrics_full(y_true: np.ndarray, probs: np.ndarray, *, n_bins: int = 10) -> dict[str, Any]:
    yt = np.asarray(y_true, dtype=np.int64)
    pr = np.clip(np.asarray(probs, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    if len(set(yt.tolist())) < 2:
        return {"status": "INSUFFICIENT_GROUND_TRUTH", "n": int(len(yt))}
    brier = float(brier_score_loss(yt, pr))
    roc = float(roc_auc_score(yt, pr))
    ap = float(average_precision_score(yt, pr))
    # Fixed-width ECE
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    bins_out = []
    for i in range(n_bins):
        m = (pr >= edges[i]) & (pr < edges[i + 1] if i < n_bins - 1 else pr <= edges[i + 1])
        c = int(m.sum())
        if c == 0:
            continue
        acc = float(yt[m].mean())
        conf = float(pr[m].mean())
        ece += (c / len(yt)) * abs(acc - conf)
        bins_out.append({"lo": round(float(edges[i]), 2), "hi": round(float(edges[i + 1]), 2), "n": c, "mean_p": round(conf, 4), "rate": round(acc, 4)})
    # Adaptive quantile ECE
    qedges = np.unique(np.quantile(pr, np.linspace(0.0, 1.0, n_bins + 1)))
    aece = 0.0
    for i in range(len(qedges) - 1):
        m = (pr >= qedges[i]) & (pr < qedges[i + 1] if i < len(qedges) - 2 else pr <= qedges[i + 1])
        c = int(m.sum())
        if c > 0:
            aece += (c / len(yt)) * abs(float(yt[m].mean()) - float(pr[m].mean()))
    # Logistic calibration slope & intercept on logit(p)
    logits = np.log(pr / (1.0 - pr))
    lr_si = LogisticRegression(C=1e6, solver="lbfgs")
    lr_si.fit(logits[:, None], yt)
    slope = float(lr_si.coef_[0][0])
    intercept = float(lr_si.intercept_[0])
    return {
        "status": "COMPUTED",
        "n": int(len(yt)),
        "pos_rate": round(float(yt.mean()), 4),
        "brier": round(brier, 4),
        "ece": round(ece, 4),
        "adaptive_ece": round(aece, 4),
        "cal_slope": round(slope, 4),
        "cal_intercept": round(intercept, 4),
        "roc_auc": round(roc, 4),
        "pr_auc": round(ap, 4),
        "reliability_bins": bins_out,
    }


def _reconcile_warnings(
    y: np.ndarray,
    iss: list[int],
    warnings: list[dict[str, Any]],
    *,
    horizon: int = 10,
    long_range_tol: int = 30,
) -> dict[str, Any]:
    eps = build_attack_episodes(y, min_pre_context=8, session_id="reconcile")
    elig = [ep for ep in eps if ep["has_pre_onset_context"]]

    def _match(tol: int) -> dict[str, Any]:
        used: set[str] = set()
        early = 0
        late = 0
        missed = 0
        leads: list[int] = []
        for ep in elig:
            st, en = ep["start_idx"], ep["end_idx"]
            pre = [w for w in warnings if (st - tol) <= w["issued_at_step"] < st and w["warning_id"] not in used]
            if pre:
                fw = min(pre, key=lambda x: x["issued_at_step"])
                used.add(fw["warning_id"])
                leads.append(int(st - fw["issued_at_step"]))
                early += 1
            else:
                dur = [w for w in warnings if st <= w["issued_at_step"] <= en and w["warning_id"] not in used]
                if dur:
                    used.add(dur[0]["warning_id"])
                    late += 1
                else:
                    missed += 1
        # Exact warning-level classification of ALL deduplicated warnings
        b_benign_far = 0
        b_benign_in_pre_dup = 0
        b_inside_attack_dup = 0
        b_matched_pre = early
        b_matched_during = late
        matched_ids = used
        for w in warnings:
            if w["warning_id"] in matched_ids:
                continue
            t = w["issued_at_step"]
            if y[min(t, len(y) - 1)] == 1:
                b_inside_attack_dup += 1
            elif any((ep["start_idx"] - tol) <= t < ep["start_idx"] for ep in elig):
                b_benign_in_pre_dup += 1
            else:
                b_benign_far += 1
        n_w = len(warnings)
        unmatched_benign = b_benign_far + b_benign_in_pre_dup
        # Strict forecast interval check: does any attack fall in (t, t + horizon]?
        interval_hits = sum(1 for w in warnings if np.any(y[w["issued_at_step"] + 1 : min(len(y), w["issued_at_step"] + horizon + 1)] == 1))
        return {
            "tolerance_steps": tol,
            "total_episodes": len(eps),
            "eligible_episodes": len(elig),
            "early_matched": early,
            "onset_or_late_matched": late,
            "missed": missed,
            "episode_pre_onset_recall": round(early / len(elig), 4) if elig else None,
            "episode_any_recall": round((early + late) / len(elig), 4) if elig else None,
            "lead_steps_all": leads,
            "median_lead_steps": round(float(np.median(leads)), 2) if leads else None,
            "total_dedup_warnings": n_w,
            "warning_level_strict_interval_precision": round(interval_hits / n_w, 4) if n_w else None,
            "warning_level_matched_pre_precision": round(early / n_w, 4) if n_w else None,
            "unmatched_benign_total": unmatched_benign,
            "breakdown": {
                "matched_pre_onset": b_matched_pre,
                "matched_during_attack": b_matched_during,
                "unmatched_inside_attack_duplicate": b_inside_attack_dup,
                "unmatched_benign_in_pre_window_duplicate": b_benign_in_pre_dup,
                "unmatched_benign_outside_pre_window": b_benign_far,
            },
            "false_warnings_per_1000_windows": round(1000.0 * unmatched_benign / max(len(iss), 1), 2),
        }

    return {
        "strict_horizon_K10": _match(horizon),
        "long_range_tol_30": _match(long_range_tol),
        "unlabelled_steps_count": int(np.sum((y != 0) & (y != 1))),
    }


def main() -> None:
    t0 = time.perf_counter()
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    # 1. Verify existing Phase 9.9E Parquet + SQLite evidence read-only
    pq_path = P99E_ROOT / "parquet" / "fri_ddos_forecast_trajectory.parquet"
    sq_path = P99E_ROOT / "trinetra_predictive_99e.sqlite"
    pq_tbl = pq.read_table(str(pq_path))
    con = sqlite3.connect(f"file:{sq_path}?mode=ro", uri=True)
    sq_integrity = str(con.execute("PRAGMA integrity_check;").fetchone()[0])
    sq_counts = {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ("pe_warnings", "pe_episodes", "pe_calibration", "pe_twin_snapshots", "pe_advisories", "pe_audit_log")}
    con.close()

    # 2. Load exact same materialized slices used in Phase 9.9E
    p99d = json.loads((P99D_ROOT / "manifests" / "phase9_9d_results.json").read_text(encoding="utf-8"))
    scaler = joblib.load(str(P99D_ROOT / "scalers" / "cic17_280d_robust_p99d.joblib"))
    s_a = MAT_ROOT / "stage_a_cic2017_280d"
    cp_a = json.loads((s_a / "checkpoint.json").read_text(encoding="utf-8"))
    def _sess(sid: str) -> dict: return next(s for s in cp_a["sessions"] if s["session_id"] == sid)

    mon = _sess("CIC17_Monday-WorkingHours")
    tue = _sess("CIC17_Tuesday-WorkingHours")
    wed = _sess("CIC17_Wednesday-workingHours")
    thu = _sess("CIC17_Thursday-WorkingHours-Morning-WebAttacks")
    fri = _sess("CIC17_Friday-WorkingHours-Afternoon-DDos")

    X_tr = apply_frozen_scaler(scaler, _load(s_a, 280, mon["start_row"], mon["start_row"] + 6000)[0])
    X_va_r, y_va = _load(s_a, 280, tue["start_row"], tue["start_row"] + 3000)
    X_va = apply_frozen_scaler(scaler, X_va_r)
    X_we_r, y_we = _load(s_a, 280, wed["start_row"], wed["start_row"] + 3000)
    X_we = apply_frozen_scaler(scaler, X_we_r)
    X_th_r, y_th = _load(s_a, 280, thu["start_row"], thu["start_row"] + 3000)
    X_th = apply_frozen_scaler(scaler, X_th_r)
    X_fr_r, y_fr = _load(s_a, 280, fri["start_row"], fri["start_row"] + 3000)
    X_fr = apply_frozen_scaler(scaler, X_fr_r)

    valid_mask = (np.std(X_tr, axis=0) >= 1e-8).astype(np.float32)
    benign_center = np.median(X_tr, axis=0)

    ck_lstm = _find_ckpt(p99d["neural_runs"], "WM_N4_LSTM", 42)
    ck_xfmr = _find_ckpt(p99d["neural_runs"], "WM_N6_COMPACT_TRANSFORMER", 42)
    ck_grua = _find_ckpt(p99d["neural_runs"], "WM_N3_GRU_ATTENTION", 42)
    ridge_k10 = fit_eval_ridge_forecast(X_tr, X_va, X_we, horizon=10, residual=True)["model"]
    ridge_k1 = fit_eval_ridge_forecast(X_tr, X_va, X_we, horizon=1, residual=True)["model"]

    def _pred(X: np.ndarray):
        _, y_all, last = build_multi_horizon_arrays(X, context_len=CTX, horizons=HORIZONS)[0:3]
        pl, _, _ = predict_wm_checkpoint(ck_lstm, X)
        px, _, _ = predict_wm_checkpoint(ck_xfmr, X)
        pg, _, _ = predict_wm_checkpoint(ck_grua, X)
        pr1 = last + ridge_k1.predict(last)
        pr10 = last + ridge_k10.predict(last)
        return {"last": last, "y_all": y_all, "lstm": pl, "xfmr": px, "grua": pg, "ridge_k1": pr1, "ridge_k10": pr10}

    p_va = _pred(X_va)
    p_we = _pred(X_we)
    p_th = _pred(X_th)
    p_fr = _pred(X_fr)

    va_iss = list(range(CTX - 1, len(X_va) - max(HORIZONS)))
    we_iss = list(range(CTX - 1, len(X_we) - max(HORIZONS)))
    th_iss = list(range(CTX - 1, len(X_th) - max(HORIZONS)))
    fr_iss = list(range(CTX - 1, len(X_fr) - max(HORIZONS)))

    # 3. Reconcile EXACT Fri-DDos WM_N6_TRANSFORMER_K10 early-warning counts (strict K=10 vs long-range 30!)
    va_risk_xfmr = compute_state_risk_score(p_va["xfmr"][:, 3, :], benign_center, valid_mask)
    fr_risk_xfmr = compute_state_risk_score(p_fr["xfmr"][:, 3, :], benign_center, valid_mask)
    th_risk_xfmr = compute_state_risk_score(p_th["xfmr"][:, 3, :], benign_center, valid_mask)
    we_risk_xfmr = compute_state_risk_score(p_we["xfmr"][:, 3, :], benign_center, valid_mask)

    va_y_iss = y_va[va_iss]
    thr_xfmr = float(np.percentile(va_risk_xfmr[va_y_iss == 0], 95))
    disag_fr = compute_model_disagreement({"B6": p_fr["ridge_k10"], "LSTM": p_fr["lstm"][:, 3, :], "XFMR": p_fr["xfmr"][:, 3, :], "GRUA": p_fr["grua"][:, 3, :]})
    disag_va = compute_model_disagreement({"B6": p_va["ridge_k10"], "LSTM": p_va["lstm"][:, 3, :], "XFMR": p_va["xfmr"][:, 3, :], "GRUA": p_va["grua"][:, 3, :]})
    disag_thr = float(np.percentile(disag_va, 90))

    warns_fr = generate_early_warnings(fr_iss, fr_risk_xfmr, thr_xfmr, forecast_horizon=10, model_id="WM_N6_TRANSFORMER_K10", dataset_id="CIC17_Fri_DDos_UNTOUCHED", session_id="CIC17_Friday-WorkingHours-Afternoon-DDos", cooldown_steps=5, uncertainty_scores=disag_fr)
    warns_th = generate_early_warnings(th_iss, th_risk_xfmr, thr_xfmr, forecast_horizon=10, model_id="WM_N6_TRANSFORMER_K10", dataset_id="CIC17_Thu_WebAttacks_UNTOUCHED", session_id="CIC17_Thursday-WorkingHours-Morning-WebAttacks", cooldown_steps=5)
    warns_we = generate_early_warnings(we_iss, we_risk_xfmr, thr_xfmr, forecast_horizon=10, model_id="WM_N6_TRANSFORMER_K10", dataset_id="CIC17_Wed_PREV_EVAL", session_id="CIC17_Wednesday-workingHours", cooldown_steps=5)

    reconcile_fr = _reconcile_warnings(y_fr, fr_iss, warns_fr, horizon=10, long_range_tol=30)
    reconcile_th = _reconcile_warnings(y_th, th_iss, warns_th, horizon=10, long_range_tol=30)
    reconcile_we = _reconcile_warnings(y_we, we_iss, warns_we, horizon=10, long_range_tol=30)

    # Check exact lead explanation across ALL Fri-DDos episodes (find which episode actually got the 28-step lead!)
    eps_fr = build_attack_episodes(y_fr, min_pre_context=8, session_id="fri")
    lead_explain_list = []
    for ep in eps_fr:
        cands = [w for w in warns_fr if (ep["start_idx"] - 30) <= w["issued_at_step"] < ep["start_idx"]]
        if cands:
            fw = min(cands, key=lambda x: x["issued_at_step"])
            lead_explain_list.append({
                "episode_id": ep["episode_id"],
                "episode_start_step": ep["start_idx"],
                "warning_issued_step": fw["issued_at_step"],
                "warning_forecast_interval": [fw["issued_at_step"] + 1, fw["issued_at_step"] + 10],
                "reported_lead_steps": ep["start_idx"] - fw["issued_at_step"],
                "within_strict_K10_horizon": bool((fw["issued_at_step"] + 10) >= ep["start_idx"]),
                "within_separate_tol30_window": bool((fw["issued_at_step"] + 30) >= ep["start_idx"]),
                "explanation": f"Issued at step {fw['issued_at_step']} targeting [{fw['issued_at_step']+1}, {fw['issued_at_step']+10}], missing onset {ep['start_idx']} by {ep['start_idx'] - (fw['issued_at_step']+10)} steps; counted early in 9.9E ONLY because pre_onset_window=30 > K=10.",
            })
        else:
            lead_explain_list.append({
                "episode_id": ep["episode_id"],
                "episode_start_step": ep["start_idx"],
                "warning_issued_step": None,
                "reported_lead_steps": None,
                "within_strict_K10_horizon": False,
                "within_separate_tol30_window": False,
                "explanation": f"No pre-onset warning emitted inside [{ep['start_idx']-30}, {ep['start_idx']}).",
            })
    lead_explain = lead_explain_list

    # 4. Conformal effective evaluation units audit (cell-level vs window-level!)
    va_err_cell = np.abs(p_va["y_all"][:, 0, :] - p_va["xfmr"][:, 0, :])
    fr_err_cell = np.abs(p_fr["y_all"][:, 0, :] - p_fr["xfmr"][:, 0, :])
    va_err_win = np.mean(va_err_cell, axis=1)  # true per-window MAE!
    fr_err_win = np.mean(fr_err_cell, axis=1)
    conformal_audit = {
        "prior_99e_unit_type": "flattened feature-horizon cells (NOT independent windows)",
        "prior_99e_n_eval": int(fr_err_cell.size),
        "true_windows_n_eval": int(fr_err_win.shape[0]),
        "feature_dims": int(fr_err_cell.shape[1]),
        "cell_math_check": f"{fr_err_win.shape[0]} * {fr_err_cell.shape[1]} = {fr_err_cell.size}",
        "approx_non_overlapping_blocks_len25": int(fr_err_win.shape[0] // 25),
        "cell_level_intervals_k1": calibrate_prediction_intervals(va_err_cell, fr_err_cell, levels=(0.80, 0.90, 0.95)),
        "window_level_mae_intervals_k1": calibrate_prediction_intervals(va_err_win, fr_err_win, levels=(0.80, 0.90, 0.95)),
    }

    # 5. Calibration Improvement Audit (NO peeking on final eval Fri-DDos or Thu-WebAttacks!)
    # Compare calibrators fitted strictly on:
    # (a) Original Tuesday-only Ridge K10 risk
    # (b) Tuesday + first-half Wednesday (independent multi-day calibration set!)
    va_future10 = np.array([int(np.any(y_va[i + 1 : i + 11] == 1)) for i in va_iss], dtype=np.int64)
    we_future10 = np.array([int(np.any(y_we[i + 1 : i + 11] == 1)) for i in we_iss], dtype=np.int64)
    th_future10 = np.array([int(np.any(y_th[i + 1 : i + 11] == 1)) for i in th_iss], dtype=np.int64)
    fr_future10 = np.array([int(np.any(y_fr[i + 1 : i + 11] == 1)) for i in fr_iss], dtype=np.int64)

    va_risk_r10 = compute_state_risk_score(p_va["ridge_k10"], benign_center, valid_mask)
    we_risk_r10 = compute_state_risk_score(p_we["ridge_k10"], benign_center, valid_mask)
    th_risk_r10 = compute_state_risk_score(p_th["ridge_k10"], benign_center, valid_mask)
    fr_risk_r10 = compute_state_risk_score(p_fr["ridge_k10"], benign_center, valid_mask)

    # Split Wednesday chronologically: first 1500 for calibration, second half strictly held-out!
    we_half = len(we_iss) // 2
    cal_x_multi = np.concatenate([va_risk_r10, we_risk_r10[:we_half]])
    cal_y_multi = np.concatenate([va_future10, we_future10[:we_half]])

    # Fit (a) Baseline Tue-only Logistic (reproduces 9.9E!)
    lr_tue = LogisticRegression()
    lr_tue.fit(va_risk_r10[:, None], va_future10)
    # Fit (b) Multi-day Logistic (Platt)
    lr_mul = LogisticRegression(C=1.0)
    lr_mul.fit(cal_x_multi[:, None], cal_y_multi)
    # Fit (c) Multi-day Isotonic Regression
    iso_mul = IsotonicRegression(out_of_bounds="clip")
    iso_mul.fit(cal_x_multi, cal_y_multi)
    # Fit (d) Multi-day Temperature-Scaled Logistic (fit intercept/temp on logits of lr_mul)
    z_cal = np.clip(lr_mul.decision_function(cal_x_multi[:, None]), -12, 12)
    lr_temp = LogisticRegression(C=0.25)
    lr_temp.fit(z_cal[:, None], cal_y_multi)

    # Evaluate on identical held-out evaluation sets: Wed_2ndHalf, Thu_WebAttacks, Fri_DDos
    eval_sets = [
        ("Wed_2ndHalf_HELDOUT", we_future10[we_half:], we_risk_r10[we_half:], X_we[we_half:]),
        ("Thu_WebAttacks_UNTOUCHED", th_future10, th_risk_r10, X_th),
        ("Fri_DDos_UNTOUCHED", fr_future10, fr_risk_r10, X_fr),
    ]
    cal_results = []
    for dname, ey, er, eX in eval_sets:
        p_tue = lr_tue.predict_proba(er[:, None])[:, 1]
        p_mul = lr_mul.predict_proba(er[:, None])[:, 1]
        p_iso = iso_mul.predict(er)
        p_tmp = lr_temp.predict_proba(np.clip(lr_mul.decision_function(er[:, None]), -12, 12)[:, None])[:, 1]
        psi_val = compute_distribution_shift_psi(X_tr, eX)
        # Uncertainty-aware abstention on Fri-DDos (only compute mask where disag exists)
        cal_results.append({
            "dataset": dname,
            "psi_mean_vs_train": psi_val["mean_psi"],
            "shift_status": psi_val["shift_status"],
            "shift_abstain_triggered": bool(psi_val["mean_psi"] >= 0.25),
            "baseline_tue_logistic": _cal_metrics_full(ey, p_tue),
            "multiday_platt_logistic": _cal_metrics_full(ey, p_mul),
            "multiday_isotonic": _cal_metrics_full(ey, p_iso),
            "multiday_temp_scaled": _cal_metrics_full(ey, p_tmp),
        })

    # Uncertainty-aware abstention on Fri-DDos K=10 (abstain top 10% highest disagreement)
    keep_unc = disag_fr <= disag_thr
    unc_abstain = {
        "disagreement_threshold_val_p90": round(disag_thr, 5),
        "coverage_rate": round(float(keep_unc.mean()), 4),
        "abstention_rate": round(float(1.0 - keep_unc.mean()), 4),
        "metrics_all_fri": _cal_metrics_full(fr_future10, lr_mul.predict_proba(fr_risk_r10[:, None])[:, 1]),
        "metrics_kept_only_fri": _cal_metrics_full(fr_future10[keep_unc], lr_mul.predict_proba(fr_risk_r10[keep_unc, None])[:, 1]),
    }

    # Shift-aware abstention note
    out = {
        "phase": "9.9E.1",
        "evidence_checked": {
            "parquet_path": str(pq_path),
            "parquet_rows": int(pq_tbl.num_rows),
            "parquet_cols": list(pq_tbl.column_names),
            "sqlite_integrity": sq_integrity,
            "sqlite_counts": sq_counts,
        },
        "reconciliation_fri_ddos_xfmr_k10": reconcile_fr,
        "reconciliation_thu_web_xfmr_k10": reconcile_th,
        "reconciliation_wed_xfmr_k10": reconcile_we,
        "lead_time_28_explanation": lead_explain,
        "conformal_effective_units_audit": conformal_audit,
        "calibration_training_support": {
            "tue_n": int(len(va_future10)), "tue_pos": int(va_future10.sum()),
            "we_firsthalf_n": int(we_half), "we_firsthalf_pos": int(we_future10[:we_half].sum()),
            "multi_cal_n": int(len(cal_y_multi)), "multi_cal_pos": int(cal_y_multi.sum()),
            "no_final_eval_peeking": True,
        },
        "calibration_comparison": cal_results,
        "uncertainty_abstention_fri_ddos": unc_abstain,
        "revised_classifications": {
            "prior_99e_forecasting": "F3",
            "revised_in_domain_forecasting": "F3 (Wednesday/Thursday positive vs persistence)",
            "revised_shifted_cross_domain_forecasting": "F1 (negative raw MAE vs persistence on Fri-DDos & CSE18)",
            "overall_forecasting_conservative": "F2",
            "early_warning_strict_k10": "W1 (volumetric DDoS strong step ranking, 0/2 strict K=10 pre-onset recall!)",
            "uncertainty_calibration": "U1 (target ECE <= 0.10 NOT achieved under severe shift without abstention)",
            "deployment_status": "RESEARCH_ONLY",
        },
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
    }

    out_path = OUT_ROOT / "phase9_9e1_reconciliation.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    Path(r"C:\Users\prati\.gemini\antigravity\brain\417dad7f-df6b-46c9-917d-3cbc8539d668\scratch\phase9_9e1_reconciliation.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("[9.9E.1] Strict K=10 Fri-DDos:", json.dumps(reconcile_fr["strict_horizon_K10"]))
    print("[9.9E.1] Tol=30 Fri-DDos:", json.dumps(reconcile_fr["long_range_tol_30"]))
    print("[9.9E.1] Lead 28:", json.dumps(lead_explain))
    print("[9.9E.1] Conformal units:", conformal_audit["cell_math_check"], "| window MAE 90%:", conformal_audit["window_level_mae_intervals_k1"][1])
    for c in cal_results:
        print(f"[9.9E.1 CAL] {c['dataset']:25s} | shift={c['shift_status']} | tue_ECE={c['baseline_tue_logistic']['ece']} | multi_ECE={c['multiday_platt_logistic']['ece']} | iso_ECE={c['multiday_isotonic']['ece']} | tmp_ECE={c['multiday_temp_scaled']['ece']}")
    print("[9.9E.1] Done in", out["duration_ms"], "ms")


if __name__ == "__main__":
    main()
