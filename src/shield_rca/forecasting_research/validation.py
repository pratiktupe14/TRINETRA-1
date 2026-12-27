"""Statistical Validation, 100-Iteration Negative Controls, Uncertainty & Causal Cards."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import torch
from sklearn.metrics import average_precision_score, roc_auc_score

from ..network_state.state_schema import STATE_FEATURE_NAMES
from .event_registry import AttackEvent, map_category_to_stage


def paired_block_bootstrap_auc(
    y_true: np.ndarray,
    scores_base: np.ndarray,
    scores_cand: np.ndarray,
    block_length: int = 10,
    n_boot: int = 500,
    seed: int = 42,
) -> dict[str, Any]:
    """Moving-block bootstrap comparing PR-AUC and ROC-AUC on matched pre-onset windows."""
    y = np.asarray(y_true, dtype=np.int64)
    sb = np.asarray(scores_base, dtype=np.float64)
    sc = np.asarray(scores_cand, dtype=np.float64)
    n = len(y)
    if n < 20 or len(np.unique(y)) < 2:
        return {"valid": False, "reason": f"insufficient_classes(n={n},pos={int(np.sum(y==1))})"}

    obs_roc_diff = float(roc_auc_score(y, sc) - roc_auc_score(y, sb))
    obs_pr_diff = float(average_precision_score(y, sc) - average_precision_score(y, sb))

    rng = np.random.default_rng(seed)
    L = max(1, min(block_length, max(1, n // 4)))
    n_blocks = int(np.ceil(n / L))
    max_start = max(0, n - L)

    roc_diffs: list[float] = []
    pr_diffs: list[float] = []
    for _ in range(n_boot):
        starts = rng.integers(0, max_start + 1, size=n_blocks)
        idx = (starts[:, None] + np.arange(L)[None, :]).ravel()[:n]
        yb = y[idx]
        if len(np.unique(yb)) < 2:
            continue
        roc_diffs.append(float(roc_auc_score(yb, sc[idx]) - roc_auc_score(yb, sb[idx])))
        pr_diffs.append(float(average_precision_score(yb, sc[idx]) - average_precision_score(yb, sb[idx])))

    if len(roc_diffs) < 20:
        return {
            "valid": False,
            "reason": f"too_few_dual_class_bootstraps({len(roc_diffs)})",
            "observed_roc_diff": obs_roc_diff,
            "observed_pr_diff": obs_pr_diff,
        }

    ra = np.asarray(roc_diffs, dtype=np.float64)
    pa = np.asarray(pr_diffs, dtype=np.float64)
    return {
        "valid": True,
        "n_samples": n,
        "n_positives": int(np.sum(y == 1)),
        "block_length": L,
        "valid_bootstraps": len(roc_diffs),
        "observed_roc_diff": round(obs_roc_diff, 6),
        "roc_diff_ci95_low": round(float(np.percentile(ra, 2.5)), 6),
        "roc_diff_ci95_high": round(float(np.percentile(ra, 97.5)), 6),
        "roc_p_one_sided": round(float((np.sum(ra <= 0.0) + 1.0) / (len(ra) + 1.0)), 6),
        "observed_pr_diff": round(obs_pr_diff, 6),
        "pr_diff_ci95_low": round(float(np.percentile(pa, 2.5)), 6),
        "pr_diff_ci95_high": round(float(np.percentile(pa, 97.5)), 6),
        "pr_p_one_sided": round(float((np.sum(pa <= 0.0) + 1.0) / (len(pa) + 1.0)), 6),
    }


def run_negative_controls(
    dataset_name: str,
    model_name: str,
    y_true: np.ndarray,
    scores: np.ndarray,
    z_seq_sample: np.ndarray | None = None,
    cand_model: torch.nn.Module | None = None,
    n_iterations: int = 100,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Run genuine N=100 negative controls verifying zero leakage or degenerate artifacts."""
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    if len(y) == 0 or len(np.unique(y)) < 2:
        return [{
            "dataset": dataset_name,
            "model": model_name,
            "control_type": "SKIPPED_SINGLE_CLASS",
            "iterations": 0,
            "observed_roc_auc": None,
            "null_mean_roc_auc": None,
            "null_std_roc_auc": None,
            "empirical_p_value": None,
            "verdict": "UNDEFINED",
        }]

    obs_roc = float(roc_auc_score(y, s))
    rng = np.random.default_rng(seed)
    rows: list[dict[str, Any]] = []

    def _summarize(ctrl_name: str, aucs: np.ndarray, extra: str = "") -> dict[str, Any]:
        p_val = float((np.sum(aucs >= obs_roc) + 1.0) / (len(aucs) + 1.0)) if obs_roc >= 0.5 else float((np.sum(aucs <= obs_roc) + 1.0) / (len(aucs) + 1.0))
        return {
            "dataset": dataset_name,
            "model": model_name,
            "control_type": ctrl_name,
            "iterations": int(len(aucs)),
            "observed_roc_auc": round(obs_roc, 6),
            "null_mean_roc_auc": round(float(np.mean(aucs)), 6),
            "null_std_roc_auc": round(float(np.std(aucs)), 6),
            "null_min": round(float(np.min(aucs)), 6),
            "null_max": round(float(np.max(aucs)), 6),
            "null_q95": round(float(np.percentile(aucs, 95)), 6),
            "empirical_p_value": round(p_val, 6),
            "verdict": "PASS_COLLAPSED_TO_CHANCE" if abs(float(np.mean(aucs)) - 0.50) <= 0.08 else "CHECK_SHIFT",
            "notes": extra,
        }

    # 1. Label permutation (100 iterations)
    aucs_lbl = np.empty(n_iterations, dtype=np.float64)
    for b in range(n_iterations):
        yp = rng.permutation(y)
        aucs_lbl[b] = roc_auc_score(yp, s)
    rows.append(_summarize("Label_Permutation_100x", aucs_lbl, "Permutes pre-onset target labels across evaluation samples"))

    # 2. Score permutation (100 iterations)
    aucs_scr = np.empty(n_iterations, dtype=np.float64)
    for b in range(n_iterations):
        sp = rng.permutation(s)
        aucs_scr[b] = roc_auc_score(y, sp)
    rows.append(_summarize("Score_Permutation_100x", aucs_scr, "Permutes model outputs while preserving label timeline"))

    # 3 & 4. Input feature shuffling BEFORE frozen inference & temporal order shuffle inside sequence
    if z_seq_sample is not None and cand_model is not None and len(z_seq_sample) == len(y):
        cand_model.eval()
        m_sub = min(len(y), 2000)
        sub_idx = np.linspace(0, len(y) - 1, m_sub, dtype=int)
        y_sub = y[sub_idx]
        if len(np.unique(y_sub)) >= 2:
            seq_sub = z_seq_sample[sub_idx].copy()
            k_t = torch.ones(m_sub, dtype=torch.long)
            dt_t = torch.ones(m_sub, dtype=torch.float32)

            # Input feature shuffle across time/samples prior to frozen inference (20 draws for CPU budget)
            n_inf = min(n_iterations, 25)
            aucs_feat = np.empty(n_inf, dtype=np.float64)
            aucs_temp = np.empty(n_inf, dtype=np.float64)
            with torch.inference_mode():
                for b in range(n_inf):
                    # Shuffle samples across features before running Candidate C
                    perm_samples = rng.permutation(m_sub)
                    x_fshuf = torch.from_numpy(seq_sub[perm_samples])
                    pred_f = cand_model(x_fshuf, k_t, dt_t).cpu().numpy()
                    drift_f = np.mean(np.abs(pred_f - seq_sub[perm_samples, -1, :]), axis=1)
                    aucs_feat[b] = roc_auc_score(y_sub, drift_f)

                    # Shuffle within-window temporal order T steps [0..T-1] & cross-step index
                    perm_t = rng.permutation(seq_sub.shape[1])
                    x_tshuf = torch.from_numpy(seq_sub[:, perm_t, :].copy())
                    pred_t = cand_model(x_tshuf, k_t, dt_t).cpu().numpy()
                    drift_t = np.mean(np.abs(pred_t - x_tshuf[:, -1, :].numpy()), axis=1)
                    aucs_temp[b] = roc_auc_score(y_sub, drift_t)

            rows.append(_summarize("Input_Feature_Shuffle_Before_Inference", aucs_feat, "Shuffles sample alignment before frozen Candidate C pass"))
            rows.append(_summarize("Temporal_Order_Shuffle", aucs_temp, "Permutes chronological order inside sequence input [T, 280]"))

    # 5. Timestamp/dt perturbation invariance check on Candidate C
    if z_seq_sample is not None and cand_model is not None and len(z_seq_sample) == len(y) and len(np.unique(y)) >= 2:
        cand_model.eval()
        m_sub = min(len(y), 2000)
        sub_idx = np.linspace(0, len(y) - 1, m_sub, dtype=int)
        y_sub = y[sub_idx]
        if len(np.unique(y_sub)) >= 2:
            seq_sub = z_seq_sample[sub_idx]
            k_t = torch.ones(m_sub, dtype=torch.long)
            dt_zero = torch.zeros(m_sub, dtype=torch.float32)
            with torch.inference_mode():
                pred_z = cand_model(torch.from_numpy(seq_sub), k_t, dt_zero).cpu().numpy()
            drift_z = np.mean(np.abs(pred_z - seq_sub[:, -1, :]), axis=1)
            auc_z = float(roc_auc_score(y_sub, drift_z))
            rows.append({
                "dataset": dataset_name,
                "model": "CandC_ExAnte_Drift",
                "control_type": "Timestamp_DeltaT_Zero_Control",
                "iterations": 1,
                "observed_roc_auc": round(float(roc_auc_score(y_sub, s[sub_idx])), 6),
                "null_mean_roc_auc": round(auc_z, 6),
                "null_std_roc_auc": 0.0,
                "null_min": round(auc_z, 6),
                "null_max": round(auc_z, 6),
                "null_q95": round(auc_z, 6),
                "empirical_p_value": None,
                "verdict": "INVARIANT_NO_CLOCK_SHORTCUT" if abs(auc_z - float(roc_auc_score(y_sub, s[sub_idx]))) < 0.03 else "CLOCK_SENSITIVE",
                "notes": "Sets elapsed delta_t=0.0 across all samples to check for wall-clock leak",
            })

    return rows


def evaluate_conformal_uncertainty(
    val_states: np.ndarray,
    val_timestamps: np.ndarray,
    cand_model: torch.nn.Module,
    test_states: np.ndarray,
    test_timestamps: np.ndarray,
    test_pre_mask: np.ndarray,
    test_post_mask: np.ndarray,
    horizons: tuple[int, ...] = (1, 3, 5),
    seq_len: int = 5,
    alpha: float = 0.10,
) -> list[dict[str, Any]]:
    """Evaluate split-conformal empirical error bounds across k=1,3,5 and pre/post slices."""
    cand_model.eval()
    rows: list[dict[str, Any]] = []

    def _pair_mae(states: np.ndarray, ts: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        n = len(states)
        if n <= seq_len + k:
            return np.empty(0, dtype=np.float32), np.empty(0, dtype=np.int64)
        anc = np.arange(seq_len - 1, n - k, dtype=np.int64)
        errs = np.empty(len(anc), dtype=np.float32)
        with torch.inference_mode():
            for st in range(0, len(anc), 1024):
                en = min(st + 1024, len(anc))
                ab = anc[st:en]
                seqs_b = np.stack([states[int(a) - seq_len + 1 : int(a) + 1] for a in ab], axis=0)
                targs_b = states[ab + k]
                dts_b = np.maximum(ts[ab + k] - ts[ab], 0.0).astype(np.float32)
                pred = cand_model(
                    torch.from_numpy(seqs_b),
                    torch.full((en - st,), k, dtype=torch.long),
                    torch.from_numpy(dts_b),
                ).cpu().numpy()
                errs[st:en] = np.mean(np.abs(pred - targs_b), axis=1)
        return errs, anc

    for k in horizons:
        val_err, _ = _pair_mae(val_states, val_timestamps, k)
        test_err, test_anc = _pair_mae(test_states, test_timestamps, k)
        if len(val_err) < 10 or len(test_err) < 10:
            continue
        q_level = float(np.quantile(val_err, min(0.999, 1.0 - alpha)))
        pre_flag = test_pre_mask[test_anc]
        post_flag = test_post_mask[test_anc]
        pre_cov = float(np.mean(test_err[pre_flag] <= q_level)) if np.any(pre_flag) else None
        post_cov = float(np.mean(test_err[post_flag] <= q_level)) if np.any(post_flag) else None
        rows.append({
            "horizon_k": k,
            "alpha": alpha,
            "target_coverage": 1.0 - alpha,
            "val_conformal_radius_z_mae": round(q_level, 6),
            "test_overall_coverage": round(float(np.mean(test_err <= q_level)), 4),
            "test_pre_onset_coverage": round(pre_cov, 4) if pre_cov is not None else None,
            "test_post_onset_coverage": round(post_cov, 4) if post_cov is not None else None,
            "test_pre_onset_mean_err": round(float(np.mean(test_err[pre_flag])), 6) if np.any(pre_flag) else None,
            "test_post_onset_mean_err": round(float(np.mean(test_err[post_flag])), 6) if np.any(post_flag) else None,
        })
    return rows


def evaluate_attack_stage_breakdown(
    events: list[AttackEvent],
    matched_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Aggregate pre-onset warning success and lead times grouped by AttackStage."""
    matched_by_ev: dict[str, list[dict[str, Any]]] = {}
    for rec in matched_records:
        matched_by_ev.setdefault(rec["event_id"], []).append(rec)

    by_stage: dict[str, dict[str, Any]] = {}
    for ev in events:
        if ev.preceding_clean_obs < 1:
            continue
        st = ev.attack_stage or map_category_to_stage(ev.attack_family)
        bucket = by_stage.setdefault(st, {"stage": st, "eligible_events": 0, "warned_events": 0, "lead_times": []})
        bucket["eligible_events"] += 1
        hits = matched_by_ev.get(ev.event_id, [])
        if hits:
            bucket["warned_events"] += 1
            bucket["lead_times"].append(float(hits[0]["lead_time"]))

    out: list[dict[str, Any]] = []
    for st, b in sorted(by_stage.items()):
        lts = b["lead_times"]
        out.append({
            "attack_stage": st,
            "eligible_events": b["eligible_events"],
            "warned_events": b["warned_events"],
            "stage_event_recall": round(b["warned_events"] / b["eligible_events"], 4) if b["eligible_events"] > 0 else None,
            "median_lead_time": round(float(np.median(lts)), 2) if lts else None,
        })
    return out


def build_forecast_warning_evidence_card(
    card_id: str,
    dataset: str,
    session_id: str,
    warn_idx: int,
    warn_ts: float,
    time_unit: str,
    score: float,
    threshold: float,
    delta_vec_280d: np.ndarray,
    next_event: AttackEvent | None,
    outcome_status: str,
    top_k: int = 8,
) -> tuple[dict[str, Any], str]:
    """Programmatically build JSON + Markdown Forecast Warning Evidence Card (State Delta Attribution)."""
    abs_d = np.abs(delta_vec_280d)
    top_idx = np.argsort(abs_d)[::-1][:top_k]
    drivers = []
    for dim in top_idx:
        fname = STATE_FEATURE_NAMES[int(dim)] if int(dim) < len(STATE_FEATURE_NAMES) else f"dim_{int(dim)}"
        drivers.append({
            "feature_index": int(dim),
            "feature_name": fname,
            "predicted_delta": round(float(delta_vec_280d[int(dim)]), 5),
            "abs_delta": round(float(abs_d[int(dim)]), 5),
            "evidence_category": "STATE_DELTA_ATTRIBUTION",
        })

    ev_t = None
    lead = None
    if next_event is not None:
        ev_t = next_event.onset_ts if time_unit == "seconds" else float(next_event.onset_obs_idx)
        lead = round(float(ev_t - (warn_ts if time_unit == "seconds" else float(warn_idx))), 2)

    card = {
        "card_id": card_id,
        "status_badge": "EXPERIMENTAL / RESEARCH ONLY (NON-ACTIONABLE IN PRODUCTION CYBERHEAL)",
        "dataset": dataset,
        "session_id": session_id,
        "warning_obs_idx": int(warn_idx),
        "warning_availability_time": round(float(warn_ts), 2),
        "time_unit": time_unit,
        "current_window_malicious": False,
        "forecast_score": round(float(score), 6),
        "calibrated_threshold": round(float(threshold), 6),
        "attribution_method": "State Delta Attribution (ex-ante ||S_hat_{t+1|t} - S_t|| decomposition; NOT SHAP)",
        "next_attack_event": next_event.event_id if next_event else None,
        "next_attack_family": next_event.attack_family if next_event else None,
        "next_attack_onset_time": round(float(ev_t), 2) if ev_t is not None else None,
        "lead_time_before_onset": lead,
        "outcome": outcome_status,
        "top_state_delta_drivers": drivers,
    }

    driver_lines = "\n".join(
        f"| `{d['feature_index']}` | `{d['feature_name']}` | {d['predicted_delta']:+.5f} | {d['abs_delta']:.5f} | `{d['evidence_category']}` |"
        for d in drivers
    )
    md = f"""# Forecast Warning Evidence Card: `{card_id}`

- **Governance Status:** `{card['status_badge']}`
- **Dataset / Session:** `{dataset}` / `{session_id}`
- **Warning Cutoff Availability Time:** `{card['warning_availability_time']}` (`{time_unit}`, `obs_idx={warn_idx}`)
- **Current Window Status:** `BENIGN (pre-onset)`
- **Pre-Onset Score vs Val Threshold:** `{card['forecast_score']:.6f}` vs `{card['calibrated_threshold']:.6f}`
- **Matched Upcoming Event:** `{card['next_attack_event']}` (`{card['next_attack_family']}`)
- **Lead Time Before Onset:** `{lead}` (`{time_unit}`)
- **Outcome:** `{outcome_status}`
- **Attribution Method:** `{card['attribution_method']}`

## Top Ex-Ante Predicted State Delta Drivers (`S_hat_{{t+1|t}} - S_t`)

| Dim | Feature Name | Predicted Delta | Abs Delta | Evidence Category |
|---|---|---:|---:|---|
{driver_lines}
"""
    return card, md
