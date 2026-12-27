"""Validation-Calibrated Warning Policy, Matching, Lead-Time & Safe Metrics Evaluator.

Strictly prevents test-set threshold tuning, double-counting alerts within cooldown,
active post-onset alert inflation, and undefined single-class metric errors.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from .event_registry import AttackEvent


@dataclass(frozen=True, slots=True)
class FrozenWarningPolicy:
    """Validation-calibrated operational warning policy."""

    model_name: str
    threshold: float
    persistence_k: int = 2
    cooldown_span: float = 300.0  # seconds or window_steps
    expiry_span: float = 300.0
    calibration_source: str = "VAL_BENIGN_PRE_ONSET"
    target_val_fpr: float = 0.02

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class WarningMatchResult:
    """Comprehensive pre-onset warning & lead-time evaluation summary."""

    model_name: str
    dataset: str
    horizon_label: str
    n_eligible_pre_onset: int
    n_positive_pre_onset: int
    n_events_eligible: int
    n_events_warned_pre_onset: int
    event_pre_onset_recall: float | None
    roc_auc: float | None
    pr_auc: float | None
    precision: float | None
    recall: float | None
    f1: float | None
    fpr: float | None
    brier_score: float | None
    ece_score: float | None
    false_warnings_total: int
    false_warnings_per_1k_obs: float | None
    false_warnings_per_monitored_hour: float | None
    median_lead_time: float | None
    iqr_lead_time: float | None
    min_lead_time: float | None
    max_lead_time: float | None
    matched_events: list[dict[str, Any]] = field(default_factory=list)
    undefined_reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_ece(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 10) -> float | None:
    """Expected Calibration Error across uniformly spaced probability bins [0, 1]."""
    if len(y_true) == 0 or len(np.unique(y_true)) < 2:
        return None
    p = np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)
    y = np.asarray(y_true, dtype=np.float64)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for b in range(n_bins):
        lo, hi = edges[b], edges[b + 1]
        if b == n_bins - 1:
            mask = (p >= lo) & (p <= hi)
        else:
            mask = (p >= lo) & (p < hi)
        cnt = int(np.sum(mask))
        if cnt > 0:
            acc = float(np.mean(y[mask]))
            conf = float(np.mean(p[mask]))
            ece += (cnt / len(y)) * abs(acc - conf)
    return float(ece)


def safe_binary_metrics(y_true: np.ndarray, scores: np.ndarray, threshold: float) -> tuple[dict[str, float | None], list[str]]:
    """Compute ROC-AUC, PR-AUC, Precision, Recall, F1, FPR, Brier, ECE with None on single-class."""
    y = np.asarray(y_true, dtype=np.int64)
    s = np.nan_to_num(np.asarray(scores, dtype=np.float64), nan=0.0, posinf=1.0, neginf=0.0)
    n_pos = int(np.sum(y == 1))
    n_neg = int(np.sum(y == 0))
    notes: list[str] = []

    preds = (s >= threshold).astype(np.int64)
    roc = None
    pr = None
    brier = None
    ece = None
    if n_pos > 0 and n_neg > 0:
        try:
            roc = float(roc_auc_score(y, s))
        except Exception:
            notes.append("roc_auc_failed")
        try:
            pr = float(average_precision_score(y, s))
        except Exception:
            notes.append("pr_auc_failed")
        p_clip = np.clip(s, 0.0, 1.0)
        brier = float(brier_score_loss(y, p_clip))
        ece = compute_ece(y, p_clip)
    else:
        notes.append(f"single_class_slice(n_pos={n_pos},n_neg={n_neg})")

    prec = float(precision_score(y, preds, zero_division=0)) if n_pos > 0 or np.any(preds > 0) else None
    rec = float(recall_score(y, preds, zero_division=0)) if n_pos > 0 else None
    f1 = float(f1_score(y, preds, zero_division=0)) if n_pos > 0 else None
    fp = int(np.sum((y == 0) & (preds == 1)))
    fpr = float(fp / n_neg) if n_neg > 0 else None

    return {
        "roc_auc": roc,
        "pr_auc": pr,
        "precision": prec,
        "recall": rec,
        "f1": f1,
        "fpr": fpr,
        "brier": brier,
        "ece": ece,
        "fp": fp,
    }, notes


def calibrate_warning_policy(
    model_name: str,
    val_scores: np.ndarray,
    val_y: np.ndarray,
    val_eligible_mask: np.ndarray,
    time_unit: str,
    horizon_span: float,
    target_benign_fpr: float = 0.02,
) -> FrozenWarningPolicy:
    """Select warning threshold and persistence STRICTLY on validation pre-onset split."""
    elig = val_eligible_mask.astype(bool)
    s_elig = np.asarray(val_scores[elig], dtype=np.float64)
    y_elig = np.asarray(val_y[elig], dtype=np.int64)

    neg_scores = s_elig[y_elig == 0]
    if len(neg_scores) == 0:
        neg_scores = np.asarray(val_scores, dtype=np.float64)
    if len(neg_scores) == 0:
        return FrozenWarningPolicy(
            model_name=model_name,
            threshold=0.5,
            persistence_k=2,
            cooldown_span=horizon_span,
            expiry_span=horizon_span,
            target_val_fpr=target_benign_fpr,
        )

    # Candidate persistence & quantile thresholds matching false warning budget
    best_thresh = float(np.quantile(neg_scores, 1.0 - target_benign_fpr))
    best_pers = 2
    if int(np.sum(y_elig == 1)) >= 5:
        best_score_obj = -1.0
        for p_k in (1, 2, 3):
            for q in (0.95, 0.98, 0.99):
                th = float(np.quantile(neg_scores, q))
                raw_trig = s_elig >= th
                # Vectorized persistence check over consecutive contiguous windows
                if p_k > 1 and len(raw_trig) >= p_k:
                    pers_trig = np.zeros_like(raw_trig)
                    acc = raw_trig[p_k - 1 :].copy()
                    for shift in range(1, p_k):
                        acc &= raw_trig[p_k - 1 - shift : len(raw_trig) - shift]
                    pers_trig[p_k - 1 :] = acc
                elif p_k > 1:
                    pers_trig = np.zeros_like(raw_trig)
                else:
                    pers_trig = raw_trig
                fp_rate = float(np.mean(pers_trig[y_elig == 0])) if np.any(y_elig == 0) else 0.0
                if fp_rate > max(target_benign_fpr * 1.5, 0.05):
                    continue
                rec = float(np.mean(pers_trig[y_elig == 1]))
                if rec > best_score_obj:
                    best_score_obj = rec
                    best_thresh = th
                    best_pers = p_k

    # Add strict tie jitter floor safety if negative distribution is flat
    if np.allclose(neg_scores, neg_scores[0]):
        best_thresh = float(neg_scores[0]) + 1e-6

    return FrozenWarningPolicy(
        model_name=model_name,
        threshold=float(best_thresh),
        persistence_k=int(best_pers),
        cooldown_span=float(horizon_span),
        expiry_span=float(horizon_span),
        calibration_source=f"VAL_PRE_ONSET(n_neg={len(neg_scores)},n_pos={int(np.sum(y_elig==1))})",
        target_val_fpr=float(target_benign_fpr),
    )


def evaluate_warning_policy(
    policy: FrozenWarningPolicy,
    dataset_name: str,
    horizon_label: str,
    obs_timestamps: np.ndarray,
    session_ids: np.ndarray,
    scores: np.ndarray,
    y_future: np.ndarray,
    pre_onset_mask: np.ndarray,
    events: list[AttackEvent],
    time_unit: str,
) -> WarningMatchResult:
    """Evaluate causal warning firing, event recall, lead times, and false warnings."""
    elig = pre_onset_mask.astype(bool)
    n_elig = int(np.sum(elig))
    y_elig = y_future[elig] if n_elig > 0 else np.empty(0, dtype=np.int64)
    s_elig = scores[elig] if n_elig > 0 else np.empty(0, dtype=np.float64)

    metrics, notes = safe_binary_metrics(y_elig, s_elig, policy.threshold)

    # Simulate chronological warning firing per session on strictly pre-onset observations
    fired_warnings: list[tuple[str, int, float, float]] = []  # (session_id, idx, warn_ts, score)
    unique_sessions = list(dict.fromkeys(session_ids.tolist()))

    for sid in unique_sessions:
        sid_mask = (session_ids == sid)
        sid_indices = np.flatnonzero(sid_mask)
        sid_elig = elig[sid_indices]
        if not np.any(sid_elig):
            continue
        sid_scores = scores[sid_indices]
        cand_locals = np.flatnonzero(sid_elig & (sid_scores >= policy.threshold))
        if len(cand_locals) < policy.persistence_k:
            continue
        consec = 0
        prev_local = -2
        last_warn_t = -np.inf
        sid_ts = obs_timestamps[sid_indices]
        for local_idx in cand_locals.tolist():
            if local_idx == prev_local + 1:
                consec += 1
            else:
                consec = 1
            prev_local = local_idx
            t_i = float(sid_ts[local_idx]) if time_unit == "seconds" else float(local_idx)
            if consec >= policy.persistence_k and (t_i - last_warn_t) >= policy.cooldown_span:
                fired_warnings.append((sid, int(local_idx), t_i, float(sid_scores[local_idx])))
                last_warn_t = t_i

    # Match warnings causally to eligible events (at least 1 eligible pre-onset obs precedes onset)
    eligible_events = [ev for ev in events if ev.preceding_clean_obs >= 1]
    events_by_sess: dict[str, list[AttackEvent]] = {}
    for ev in eligible_events:
        events_by_sess.setdefault(ev.session_id, []).append(ev)

    warned_event_ids: set[str] = set()
    lead_times: list[float] = []
    matched_records: list[dict[str, Any]] = []
    false_warnings = 0

    for sid, obs_i, w_ts, sc in fired_warnings:
        matched_ev = None
        for ev in events_by_sess.get(sid, []):
            ev_t = ev.onset_ts if time_unit == "seconds" else float(ev.onset_obs_idx)
            # Strict causality: warning MUST occur BEFORE onset (lead > 0) and within expiry_span
            if w_ts < ev_t <= (w_ts + policy.expiry_span):
                matched_ev = ev
                break
        if matched_ev is not None:
            ev_t = matched_ev.onset_ts if time_unit == "seconds" else float(matched_ev.onset_obs_idx)
            lead = float(ev_t - w_ts)
            if matched_ev.event_id not in warned_event_ids:
                warned_event_ids.add(matched_ev.event_id)
                lead_times.append(lead)
            matched_records.append(
                {
                    "event_id": matched_ev.event_id,
                    "session_id": sid,
                    "attack_family": matched_ev.attack_family,
                    "warn_ts": w_ts,
                    "onset_ts": ev_t,
                    "lead_time": lead,
                    "time_unit": time_unit,
                    "score": sc,
                }
            )
        else:
            false_warnings += 1

    n_ev_elig = len(eligible_events)
    ev_recall = float(len(warned_event_ids) / n_ev_elig) if n_ev_elig > 0 else None

    # Benign monitoring duration in hours (wall-clock only!) and per-1k obs
    n_ben_elig = int(np.sum(y_elig == 0)) if n_elig > 0 else 0
    fw_per_1k = float(false_warnings * 1000.0 / n_ben_elig) if n_ben_elig > 0 else None

    monitored_hours = None
    fw_per_hr = None
    if time_unit == "seconds" and n_ben_elig > 1:
        tot_sec = 0.0
        for sid in unique_sessions:
            m = (session_ids == sid) & elig & (y_future == 0)
            if np.sum(m) >= 2:
                ts_m = obs_timestamps[m]
                # Estimate bin spacing safely without summing overnight gaps
                diffs = np.diff(ts_m)
                diffs = diffs[(diffs > 0) & (diffs <= 600.0)]
                tot_sec += float(np.sum(diffs))
        if tot_sec > 0.0:
            monitored_hours = tot_sec / 3600.0
            fw_per_hr = float(false_warnings / monitored_hours)

    if lead_times:
        lt_arr = np.asarray(lead_times, dtype=np.float64)
        med_lt = float(np.median(lt_arr))
        iqr_lt = float(np.percentile(lt_arr, 75) - np.percentile(lt_arr, 25))
        min_lt = float(np.min(lt_arr))
        max_lt = float(np.max(lt_arr))
    else:
        med_lt = iqr_lt = min_lt = max_lt = None

    return WarningMatchResult(
        model_name=policy.model_name,
        dataset=dataset_name,
        horizon_label=horizon_label,
        n_eligible_pre_onset=n_elig,
        n_positive_pre_onset=int(np.sum(y_elig == 1)),
        n_events_eligible=n_ev_elig,
        n_events_warned_pre_onset=len(warned_event_ids),
        event_pre_onset_recall=ev_recall,
        roc_auc=metrics["roc_auc"],
        pr_auc=metrics["pr_auc"],
        precision=metrics["precision"],
        recall=metrics["recall"],
        f1=metrics["f1"],
        fpr=metrics["fpr"],
        brier_score=metrics["brier"],
        ece_score=metrics["ece"],
        false_warnings_total=false_warnings,
        false_warnings_per_1k_obs=fw_per_1k,
        false_warnings_per_monitored_hour=fw_per_hr,
        median_lead_time=med_lt,
        iqr_lead_time=iqr_lt,
        min_lead_time=min_lt,
        max_lead_time=max_lt,
        matched_events=matched_records,
        undefined_reasons=notes,
    )
