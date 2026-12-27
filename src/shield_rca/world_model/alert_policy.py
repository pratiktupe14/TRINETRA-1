"""Phase 6.4 Intelligent Decision & Alert Policy Engine.

Implements causal online alerting with:
- Six-tier alert classification:
  "Normal", "Observe", "Investigate", "Elevated risk", "High-risk warning", "Insufficient evidence"
- Temporal persistence (consecutive above-threshold evidence before high-risk warning)
- Hysteresis (lower exit threshold to avoid chattering around cutoffs)
- Episode/cooldown deduplication (suppresses redundant high-risk alerts per episode/window)
- Strict session-boundary state resets (zero cross-session state bleed)
- Multi-FPR threshold calibration (1%, 2%, 5% benign calibration FPR) and operational
  KPI computation (FA/hr, event recall, pre-onset lead time, duplicate rate, abstention rate).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any, Sequence

import numpy as np


class AlertLevel(str, Enum):
    NORMAL = "Normal"
    OBSERVE = "Observe"
    INVESTIGATE = "Investigate"
    ELEVATED_RISK = "Elevated risk"
    HIGH_RISK_WARNING = "High-risk warning"
    INSUFFICIENT_EVIDENCE = "Insufficient evidence"


@dataclass(frozen=True)
class AlertPolicyConfig:
    """Hyperparameters governing causal operational alert generation."""

    high_threshold: float = 0.65
    elevated_ratio: float = 0.78
    investigate_ratio: float = 0.55
    observe_ratio: float = 0.35
    hysteresis_exit_ratio: float = 0.85
    persistence_steps: int = 2
    cooldown_steps: int = 4
    min_reliability_for_warning: float = 0.35

    def scaled_thresholds(self) -> dict[str, float]:
        hi = float(np.clip(self.high_threshold, 1e-4, 0.999))
        return {
            "high": hi,
            "elevated": hi * self.elevated_ratio,
            "investigate": hi * self.investigate_ratio,
            "observe": hi * self.observe_ratio,
            "exit_high": hi * self.hysteresis_exit_ratio,
        }


@dataclass
class AlertStepDecision:
    step_idx: int
    session_id: str
    operational_risk: float
    alert_level: str
    raw_threshold_exceeded: bool
    emitted_new_warning: bool
    suppressed_by_dedup: bool
    abstained: bool
    persistence_count: int
    cooldown_remaining: int
    active_state: bool


def calibrate_fpr_thresholds(
    benign_scores: np.ndarray,
    fpr_targets: Sequence[float] = (0.01, 0.02, 0.05),
) -> dict[str, float]:
    """Calibrate threshold quantiles strictly on benign calibration scores."""
    bs = np.asarray(benign_scores, dtype=np.float64).reshape(-1)
    bs = bs[np.isfinite(bs)]
    if len(bs) == 0:
        return {f"fpr_{int(round(f * 100))}pct": 0.5 for f in fpr_targets}
    out: dict[str, float] = {}
    for f in fpr_targets:
        q = float(np.clip(1.0 - float(f), 0.50, 0.999))
        thr = float(np.quantile(bs, q))
        out[f"fpr_{int(round(f * 100))}pct"] = round(thr, 6)
    return out


class AlertPolicyEngine:
    """Stateful causal stream processor applying persistence, hysteresis, and cooldown dedup."""

    def __init__(self, config: AlertPolicyConfig | None = None) -> None:
        self.config = config or AlertPolicyConfig()
        self.reset()

    def reset(self) -> None:
        self._last_session: str | None = None
        self._persist_cnt: int = 0
        self._cooldown_rem: int = 0
        self._high_active: bool = False

    def step(
        self,
        *,
        step_idx: int,
        session_id: str,
        operational_risk: float,
        evidence_reliability: float = 1.0,
        abstain: bool = False,
    ) -> AlertStepDecision:
        if self._last_session is not None and session_id != self._last_session:
            self.reset()
        self._last_session = session_id

        risk = float(np.clip(operational_risk, 0.0, 1.0)) if np.isfinite(operational_risk) else 0.0
        rel = float(np.clip(evidence_reliability, 0.0, 1.0)) if np.isfinite(evidence_reliability) else 0.0
        th = self.config.scaled_thresholds()

        if self._cooldown_rem > 0:
            self._cooldown_rem -= 1

        if abstain or rel < self.config.min_reliability_for_warning:
            # Insufficient evidence breaks high-persistence streak without triggering alert
            self._persist_cnt = 0
            self._high_active = False
            return AlertStepDecision(
                step_idx=step_idx,
                session_id=session_id,
                operational_risk=round(risk, 6),
                alert_level=AlertLevel.INSUFFICIENT_EVIDENCE.value,
                raw_threshold_exceeded=False,
                emitted_new_warning=False,
                suppressed_by_dedup=False,
                abstained=True,
                persistence_count=0,
                cooldown_remaining=self._cooldown_rem,
                active_state=False,
            )

        raw_exceed = risk >= th["high"]
        if self._high_active:
            still_active = risk >= th["exit_high"]
            if not still_active:
                self._high_active = False
                self._persist_cnt = 0
        else:
            if raw_exceed:
                self._persist_cnt += 1
            else:
                self._persist_cnt = max(0, self._persist_cnt - 1)

        emitted = False
        suppressed = False

        if self._high_active or self._persist_cnt >= self.config.persistence_steps:
            self._high_active = True
            level = AlertLevel.HIGH_RISK_WARNING.value
            if self._cooldown_rem == 0:
                emitted = True
                self._cooldown_rem = self.config.cooldown_steps
            else:
                suppressed = True
        elif risk >= th["elevated"]:
            level = AlertLevel.ELEVATED_RISK.value
        elif risk >= th["investigate"]:
            level = AlertLevel.INVESTIGATE.value
        elif risk >= th["observe"]:
            level = AlertLevel.OBSERVE.value
        else:
            level = AlertLevel.NORMAL.value

        return AlertStepDecision(
            step_idx=step_idx,
            session_id=session_id,
            operational_risk=round(risk, 6),
            alert_level=level,
            raw_threshold_exceeded=raw_exceed,
            emitted_new_warning=emitted,
            suppressed_by_dedup=suppressed,
            abstained=False,
            persistence_count=self._persist_cnt,
            cooldown_remaining=self._cooldown_rem,
            active_state=self._high_active,
        )

    def evaluate_stream(
        self,
        *,
        operational_risk: np.ndarray,
        evidence_reliability: np.ndarray | None = None,
        abstention_mask: np.ndarray | None = None,
        session_ids: Sequence[str] | None = None,
    ) -> list[AlertStepDecision]:
        self.reset()
        n = len(operational_risk)
        rel_arr = evidence_reliability if evidence_reliability is not None else np.ones(n, dtype=np.float64)
        abs_arr = abstention_mask if abstention_mask is not None else np.zeros(n, dtype=bool)
        sids = list(session_ids) if session_ids is not None else ["session_0"] * n
        return [
            self.step(
                step_idx=i,
                session_id=str(sids[i]),
                operational_risk=float(operational_risk[i]),
                evidence_reliability=float(rel_arr[i]),
                abstain=bool(abs_arr[i]),
            )
            for i in range(n)
        ]


def evaluate_policy_kpis(
    *,
    y_true: np.ndarray,
    operational_risk: np.ndarray,
    evidence_reliability: np.ndarray | None = None,
    abstention_mask: np.ndarray | None = None,
    session_ids: Sequence[str] | None = None,
    event_uid: np.ndarray | None = None,
    time_to_onset: np.ndarray | None = None,
    timestamps: np.ndarray | None = None,
    benign_calib_scores: np.ndarray | None = None,
    step_duration_s: float = 30.0,
    fpr_targets: Sequence[float] = (0.01, 0.02, 0.05),
    persistence_steps: int = 2,
    cooldown_steps: int = 4,
) -> dict[str, Any]:
    """Evaluate persistence + cooldown + hysteresis alert policy at 1%/2%/5% benign FPR."""
    yt = (np.asarray(y_true, dtype=np.float64).reshape(-1) >= 0.5)
    scores = np.asarray(operational_risk, dtype=np.float64).reshape(-1)
    n = len(yt)
    if n == 0:
        return {"n_samples": 0, "operating_points": {}}

    cal_benign = (
        np.asarray(benign_calib_scores, dtype=np.float64)
        if benign_calib_scores is not None and len(benign_calib_scores) > 0
        else scores[~yt]
    )
    thresholds = calibrate_fpr_thresholds(cal_benign, fpr_targets=fpr_targets)
    rel_arr = evidence_reliability if evidence_reliability is not None else np.ones(n, dtype=np.float64)
    abs_arr = abstention_mask if abstention_mask is not None else np.zeros(n, dtype=bool)
    sids = list(session_ids) if session_ids is not None else ["session_0"] * n

    # Estimate total observed stream duration in hours using actual timestamps if available, else step_duration_s
    if timestamps is not None and len(timestamps) == n:
        total_sec = 0.0
        cur_start = 0
        for i in range(1, n + 1):
            if i == n or sids[i] != sids[i - 1]:
                ts_seg = np.asarray(timestamps[cur_start:i], dtype=np.float64)
                ts_fin = ts_seg[np.isfinite(ts_seg) & (ts_seg > 0)]
                if len(ts_fin) >= 2 and ts_fin[-1] > ts_fin[0]:
                    total_sec += float(ts_fin[-1] - ts_fin[0])
                else:
                    total_sec += float(i - cur_start) * step_duration_s
                cur_start = i
        total_hours = max(total_sec / 3600.0, 1e-3)
        benign_frac = max(float(np.mean(~yt)), 1e-3)
        benign_hours = max(total_hours * benign_frac, 1e-3)
    else:
        benign_hours = max((float(np.sum(~yt)) * step_duration_s) / 3600.0, 1e-3)

    results: dict[str, Any] = {}
    for label, thr in thresholds.items():
        cfg = AlertPolicyConfig(
            high_threshold=float(thr),
            persistence_steps=persistence_steps,
            cooldown_steps=cooldown_steps,
        )
        decs = AlertPolicyEngine(cfg).evaluate_stream(
            operational_risk=scores,
            evidence_reliability=rel_arr,
            abstention_mask=abs_arr,
            session_ids=sids,
        )

        # Raw threshold alerts vs policy-emitted deduplicated warnings
        raw_hits = np.array([d.raw_threshold_exceeded for d in decs], dtype=bool)
        emitted_warn = np.array([d.emitted_new_warning for d in decs], dtype=bool)
        warn_or_elev = np.array(
            [d.alert_level in (AlertLevel.HIGH_RISK_WARNING.value, AlertLevel.ELEVATED_RISK.value) for d in decs],
            dtype=bool,
        )
        high_state = np.array([d.alert_level == AlertLevel.HIGH_RISK_WARNING.value for d in decs], dtype=bool)
        abstained = np.array([d.abstained for d in decs], dtype=bool)

        n_neg = max(1, int(np.sum(~yt)))
        n_pos = max(1, int(np.sum(yt)))
        raw_fp = int(np.sum(raw_hits & (~yt)))
        policy_emitted_fp = int(np.sum(emitted_warn & (~yt)))
        policy_active_fp = int(np.sum(high_state & (~yt)))
        raw_tp = int(np.sum(raw_hits & yt))
        policy_tp = int(np.sum(high_state & yt))
        elev_tp = int(np.sum(warn_or_elev & yt))

        total_raw_alerts = int(np.sum(raw_hits))
        suppressed_cnt = int(sum(1 for d in decs if d.suppressed_by_dedup))

        # Event-level recall & pre-onset lead time
        event_recall_warn = None
        event_recall_elev = None
        n_events = 0
        lead_times: list[float] = []
        if event_uid is not None and len(event_uid) == n:
            eids = np.asarray(event_uid)
            pos_eids = sorted({int(e) for e in eids[yt] if int(e) > 0})
            n_events = len(pos_eids)
            if n_events > 0:
                recalled_warn = 0
                recalled_elev = 0
                for eid in pos_eids:
                    em = eids == eid
                    if np.any(high_state[em] | emitted_warn[em]):
                        recalled_warn += 1
                    if np.any(warn_or_elev[em]):
                        recalled_elev += 1
                    if time_to_onset is not None:
                        pre_mask = em & np.isfinite(time_to_onset) & (time_to_onset > 0) & (warn_or_elev | emitted_warn)
                        if np.any(pre_mask):
                            lead_times.append(float(np.max(time_to_onset[pre_mask])))
                event_recall_warn = round(recalled_warn / n_events, 6)
                event_recall_elev = round(recalled_elev / n_events, 6)

        results[label] = {
            "threshold": thr,
            "raw_fpr": round(raw_fp / n_neg, 6),
            "policy_step_fpr": round(policy_active_fp / n_neg, 6),
            "policy_emitted_fpr": round(policy_emitted_fp / n_neg, 6),
            "raw_step_recall": round(raw_tp / n_pos, 6),
            "policy_high_recall": round(policy_tp / n_pos, 6),
            "policy_elevated_or_high_recall": round(elev_tp / n_pos, 6),
            "raw_fa_per_hour": round(raw_fp / benign_hours, 4),
            "policy_emitted_fa_per_hour": round(policy_emitted_fp / benign_hours, 4),
            "duplicate_alert_suppression_rate": round(suppressed_cnt / max(1, total_raw_alerts), 6),
            "suppressed_alerts": suppressed_cnt,
            "emitted_warnings": int(np.sum(emitted_warn)),
            "abstention_rate": round(float(np.mean(abstained)), 6),
            "n_events": n_events,
            "event_recall_high": event_recall_warn,
            "event_recall_elevated_or_high": event_recall_elev,
            "n_events_with_preonset_lead": len(lead_times),
            "median_lead_time_s": round(float(np.median(lead_times)), 2) if lead_times else None,
            "mean_lead_time_s": round(float(np.mean(lead_times)), 2) if lead_times else None,
        }

    return {
        "n_samples": n,
        "n_positive": int(np.sum(yt)),
        "benign_hours_estimated": round(benign_hours, 4),
        "operating_points": results,
    }
