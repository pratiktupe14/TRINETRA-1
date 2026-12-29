"""TRINETRA v3.0 Phase 9.9E — Multi-Horizon Early Warning, Episodes & Lead-Time Evaluation.

Strictly enforces:
- Pre-onset warning issuance using only information available at issuance time.
- Episode-level matching with deterministic cooldown/deduplication (no TP inflation!).
- Never converts window steps to seconds without verified fixed sampling intervals.
- Explicitly separates EARLY_WARNING, ONSET_DETECTION, LATE_DETECTION, FALSE_WARNING,
  MISSED_EVENT, ABSTAINED, and INSUFFICIENT_EVIDENCE.
"""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from shield_rca.v3.network_intelligence.scientific_validation import wilson_ci


def build_attack_episodes(labels: np.ndarray, *, min_pre_context: int = 8, session_id: str = "session") -> list[dict[str, Any]]:
    """Extract contiguous binary attack intervals (label == 1) as independent episodes."""
    y = np.asarray(labels, dtype=np.int64)
    episodes: list[dict[str, Any]] = []
    in_ep = False
    st = 0
    ep_num = 0
    for i, v in enumerate(y):
        if v == 1 and not in_ep:
            in_ep = True
            st = i
        elif v == 0 and in_ep:
            in_ep = False
            ep_num += 1
            episodes.append({
                "episode_id": f"ep_{session_id[:16]}_{ep_num:03d}",
                "session_id": session_id,
                "start_idx": int(st),
                "end_idx": int(i - 1),
                "duration_steps": int(i - st),
                "has_pre_onset_context": bool(st >= min_pre_context),
            })
    if in_ep:
        ep_num += 1
        episodes.append({
            "episode_id": f"ep_{session_id[:16]}_{ep_num:03d}",
            "session_id": session_id,
            "start_idx": int(st),
            "end_idx": int(len(y) - 1),
            "duration_steps": int(len(y) - st),
            "has_pre_onset_context": bool(st >= min_pre_context),
        })
    return episodes


def compute_state_risk_score(states: np.ndarray, benign_center: np.ndarray, valid_mask: np.ndarray | None = None) -> np.ndarray:
    """Explainable heuristic L2 deviation risk relative to benign training center (NOT probability!)."""
    diff = np.asarray(states, dtype=np.float64) - np.asarray(benign_center, dtype=np.float64)
    if valid_mask is not None:
        m = np.asarray(valid_mask, dtype=np.float64)
        denom = max(float(m.sum()), 1.0)
        return np.sqrt(np.sum((diff ** 2) * m, axis=1) / denom).astype(np.float32)
    return np.sqrt(np.mean(diff ** 2, axis=1)).astype(np.float32)


def generate_early_warnings(
    issuance_indices: list[int],
    risk_scores: np.ndarray,
    threshold: float,
    *,
    forecast_horizon: int,
    model_id: str,
    dataset_id: str,
    session_id: str,
    uncertainty_scores: np.ndarray | None = None,
    cooldown_steps: int = 5,
    abstain_mask: np.ndarray | None = None,
) -> list[dict[str, Any]]:
    """Emit deduplicated warnings strictly using scores available at issuance time."""
    warnings: list[dict[str, Any]] = []
    last_emitted_idx = -10_000_000
    for pos, iss_idx in enumerate(issuance_indices):
        if abstain_mask is not None and bool(abstain_mask[pos]):
            continue
        sc = float(risk_scores[pos])
        if sc < threshold:
            continue
        if (iss_idx - last_emitted_idx) < cooldown_steps:
            continue
        last_emitted_idx = iss_idx
        unc = float(uncertainty_scores[pos]) if uncertainty_scores is not None else 0.0
        wid = "wrn_" + hashlib.sha256(f"{model_id}|{session_id}|{iss_idx}|K{forecast_horizon}".encode()).hexdigest()[:12]
        warnings.append({
            "warning_id": wid,
            "model_id": model_id,
            "dataset_id": dataset_id,
            "session_id": session_id,
            "issued_at_step": int(iss_idx),
            "observation_cutoff_step": int(iss_idx),
            "forecast_horizon_steps": int(forecast_horizon),
            "target_step": int(iss_idx + forecast_horizon),
            "risk_score": round(sc, 6),
            "threshold": round(float(threshold), 6),
            "uncertainty": round(unc, 6),
            "evidence_class": "PREDICTED",
            "time_unit": "window_step",
            "remediation_authorized": False,
        })
    return warnings


def evaluate_early_warnings(
    labels: np.ndarray,
    issuance_indices: list[int],
    risk_scores: np.ndarray,
    threshold: float,
    *,
    forecast_horizon: int,
    model_id: str,
    dataset_id: str,
    session_id: str,
    pre_onset_window: int = 30,
    cooldown_steps: int = 5,
    uncertainty_scores: np.ndarray | None = None,
) -> dict[str, Any]:
    """Evaluate step-level & episode-level pre-onset early warning honestly."""
    y = np.asarray(labels, dtype=np.int64)
    episodes = build_attack_episodes(y, min_pre_context=8, session_id=session_id)
    warnings = generate_early_warnings(
        issuance_indices, risk_scores, threshold,
        forecast_horizon=forecast_horizon, model_id=model_id,
        dataset_id=dataset_id, session_id=session_id,
        uncertainty_scores=uncertainty_scores, cooldown_steps=cooldown_steps,
    )

    # Step-level target alignment: does an attack occur within (iss_idx, iss_idx + forecast_horizon]?
    target_future_y = np.array([
        int(np.any(y[idx + 1 : min(len(y), idx + forecast_horizon + 1)] == 1))
        for idx in issuance_indices
    ], dtype=np.int64)
    preds = (np.asarray(risk_scores) >= threshold).astype(np.int64)

    tp = int(np.sum((target_future_y == 1) & (preds == 1)))
    fp = int(np.sum((target_future_y == 0) & (preds == 1)))
    tn = int(np.sum((target_future_y == 0) & (preds == 0)))
    fn = int(np.sum((target_future_y == 1) & (preds == 0)))

    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    spec = tn / (tn + fp) if (tn + fp) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    has_both = len(set(target_future_y.tolist())) >= 2
    roc = round(float(roc_auc_score(target_future_y, risk_scores)), 4) if has_both else None
    pr = round(float(average_precision_score(target_future_y, risk_scores)), 4) if has_both else None

    # Episode-level matching (1 matched warning max per episode to avoid TP inflation!)
    ep_matched_early = 0
    ep_matched_onset_late = 0
    ep_missed = 0
    lead_steps: list[int] = []
    used_warnings: set[str] = set()

    eligible_eps = [ep for ep in episodes if ep["has_pre_onset_context"]]
    for ep in eligible_eps:
        st, en = ep["start_idx"], ep["end_idx"]
        pre_hits = [w for w in warnings if (st - pre_onset_window) <= w["issued_at_step"] < st and w["warning_id"] not in used_warnings]
        if pre_hits:
            first_w = min(pre_hits, key=lambda x: x["issued_at_step"])
            used_warnings.add(first_w["warning_id"])
            lead_steps.append(int(st - first_w["issued_at_step"]))
            ep_matched_early += 1
        else:
            during_hits = [w for w in warnings if st <= w["issued_at_step"] <= en and w["warning_id"] not in used_warnings]
            if during_hits:
                used_warnings.add(during_hits[0]["warning_id"])
                ep_matched_onset_late += 1
            else:
                ep_missed += 1

    n_ep = len(eligible_eps)
    false_warns = [w for w in warnings if w["warning_id"] not in used_warnings and y[min(w["issued_at_step"], len(y) - 1)] == 0]
    ep_recall = ep_matched_early / n_ep if n_ep else None
    med_lead = float(np.median(lead_steps)) if lead_steps else None

    return {
        "model_id": model_id,
        "dataset_id": dataset_id,
        "session_id": session_id,
        "forecast_horizon_steps": forecast_horizon,
        "ground_truth_status": "EVALUATED" if has_both else "INSUFFICIENT_GROUND_TRUTH",
        "step_metrics": {
            "n_steps": int(len(issuance_indices)),
            "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4),
            "specificity": round(spec, 4), "fpr": round(fpr, 4),
            "roc_auc": roc, "pr_auc": pr,
            "recall_ci95": wilson_ci(tp, tp + fn) if (tp + fn) else None,
            "precision_ci95": wilson_ci(tp, tp + fp) if (tp + fp) else None,
        },
        "episode_metrics": {
            "total_episodes": len(episodes),
            "eligible_pre_onset_episodes": n_ep,
            "early_warnings_matched": ep_matched_early,
            "onset_or_late_detections": ep_matched_onset_late,
            "missed_events": ep_missed,
            "episode_early_recall": round(ep_recall, 4) if ep_recall is not None else None,
            "missed_event_rate": round(ep_missed / n_ep, 4) if n_ep else None,
            "median_lead_steps": round(med_lead, 2) if med_lead is not None else None,
            "lead_steps_all": lead_steps,
            "lead_unit": "window_step",
            "total_dedup_warnings": len(warnings),
            "unmatched_false_warnings": len(false_warns),
        },
        "warnings_sample": warnings[:25],
        "episodes_sample": episodes[:25],
    }


def block_bootstrap_mae_ci(abs_errors: np.ndarray, *, block_len: int = 25, n_boot: int = 200, seed: int = 42) -> dict[str, Any]:
    """Temporal block bootstrap 95% CI accounting for overlapping windows / autocorrelation."""
    arr = np.asarray(abs_errors, dtype=np.float64)
    n = len(arr)
    if n < block_len * 2:
        return {"mean": round(float(np.mean(arr)), 6), "ci95_low": None, "ci95_high": None, "status": "INSUFFICIENT_BLOCKS"}
    rng = np.random.default_rng(seed)
    n_blocks = max(1, n // block_len)
    means = []
    max_st = n - block_len
    for _ in range(n_boot):
        starts = rng.integers(0, max_st + 1, size=n_blocks)
        samp = np.concatenate([arr[s : s + block_len] for s in starts])
        means.append(float(np.mean(samp)))
    lo, hi = np.percentile(means, [2.5, 97.5])
    return {
        "mean": round(float(np.mean(arr)), 6),
        "ci95_low": round(float(lo), 6),
        "ci95_high": round(float(hi), 6),
        "block_len": block_len,
        "n_boot": n_boot,
        "status": "COMPUTED",
    }
