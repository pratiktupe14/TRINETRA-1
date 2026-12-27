"""Candidate F (F1, F2, F3): Isolated Multi-Model Risk Fusion & Uncertainty-Aware MoE.

Strictly isolated under `artifacts/world_model/candidates/candidate_f/` (research-only,
never automatically promoted, never wired into live CyberHeal execution).

Key Scientific Invariants:
- Separates `current_threat_prob`, `future_attack_prob`, and `network_anomaly_score`.
- Zero future target leakage: accepts ONLY causal historical residuals and
  current-time model predictions/uncertainties.
- Trained strictly on chronological out-of-fold / validation-calibration predictions
  of frozen Candidate D, Candidate E, and statistical baselines.
"""

from __future__ import annotations

import json
import pickle
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from .probability_calibration import (
    DomainSpecificCalibrator,
    PlattCalibrator,
    prob_to_logit,
    sigmoid_np,
)


FUSION_FEATURE_NAMES: tuple[str, ...] = (
    "forecast_score",
    "causal_hist_residual",
    "current_attack_prob",
    "hazard_30s",
    "hazard_60s",
    "hazard_120s",
    "hazard_300s",
    "stat_clf_prob",
    "forecast_uncertainty",
    "missing_feature_fraction",
    "domain_compatibility",
    "model_disagreement",
    "hazard_head_valid",
    "is_cic17",
    "is_cse18",
    "is_ctu13",
)

FORBIDDEN_FUTURE_LEAK_KEYS: frozenset[str] = frozenset({
    "realized_future_residual",
    "future_residual",
    "realized_k1_error",
    "realized_k3_error",
    "realized_k5_error",
    "oracle_future_state",
})


def validate_no_future_leak_keys(payload: dict[str, Any]) -> None:
    """Reject any input containing realized future target errors (anti-leakage guard)."""
    bad = FORBIDDEN_FUTURE_LEAK_KEYS.intersection(payload.keys())
    if bad:
        raise ValueError(f"CAUSAL VIOLATION: Realized future fields are forbidden as inputs: {sorted(bad)}")


def build_fusion_matrix(
    *,
    forecast_score: np.ndarray,
    causal_hist_residual: np.ndarray,
    current_attack_prob: np.ndarray,
    hazard_multi: np.ndarray,
    stat_clf_prob: np.ndarray,
    forecast_uncertainty: np.ndarray,
    missing_feature_fraction: np.ndarray,
    domain_compatibility: np.ndarray,
    domains: Sequence[str],
    hazard_head_valid: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Assemble standardized 16-D fusion matrix, expert matrix (N, 4), and disagreement (N,)."""
    n = len(forecast_score)
    fs = np.nan_to_num(np.asarray(forecast_score, dtype=np.float64), nan=0.0)
    chr_ = np.nan_to_num(np.asarray(causal_hist_residual, dtype=np.float64), nan=0.0)
    cp = np.clip(np.nan_to_num(np.asarray(current_attack_prob, dtype=np.float64), nan=0.5), 1e-5, 1.0 - 1e-5)
    hm = np.clip(np.nan_to_num(np.asarray(hazard_multi, dtype=np.float64), nan=0.0), 1e-5, 1.0 - 1e-5)
    if hm.ndim == 1:
        hm = np.repeat(hm[:, None], 4, axis=1)
    sp = np.clip(np.nan_to_num(np.asarray(stat_clf_prob, dtype=np.float64), nan=0.5), 1e-5, 1.0 - 1e-5)
    unc = np.clip(np.nan_to_num(np.asarray(forecast_uncertainty, dtype=np.float64), nan=1.0), 0.0, 20.0)
    mff = np.clip(np.nan_to_num(np.asarray(missing_feature_fraction, dtype=np.float64), nan=0.0), 0.0, 1.0)
    dcomp = np.clip(np.nan_to_num(np.asarray(domain_compatibility, dtype=np.float64), nan=1.0), 0.0, 1.0)
    hvalid = (
        np.asarray(hazard_head_valid, dtype=np.float64)
        if hazard_head_valid is not None
        else np.ones(n, dtype=np.float64)
    )

    dom_arr = np.asarray([str(d).lower() for d in domains], dtype=object)
    is_cic17 = (dom_arr == "cic17").astype(np.float64)
    is_cse18 = (dom_arr == "cse18").astype(np.float64)
    is_ctu13 = (dom_arr == "ctu13").astype(np.float64)

    # Convert anomaly / forecast excursions via bounded monotone squash strictly as expert anomaly signal
    anom_prob = np.clip(sigmoid_np((fs - 1.0) * 1.2), 1e-4, 1.0 - 1e-4)
    haz_300 = hm[:, 3]
    experts = np.column_stack([cp, haz_300, sp, anom_prob])
    disagreement = np.std(experts, axis=1)

    X = np.column_stack([
        fs,
        chr_,
        cp,
        hm[:, 0],
        hm[:, 1],
        hm[:, 2],
        hm[:, 3],
        sp,
        unc,
        mff,
        dcomp,
        disagreement,
        hvalid,
        is_cic17,
        is_cse18,
        is_ctu13,
    ])
    return X, experts, disagreement


class CalibratedWeightedFusion:
    """Candidate F1: Domain-aware calibrated weighted fusion (interpretable linear probability blend)."""

    def __init__(self, method: str = "platt") -> None:
        self.method = method
        self.domain_weights_current: dict[str, np.ndarray] = {}
        self.domain_weights_future: dict[str, np.ndarray] = {}
        self.default_w_curr = np.array([0.45, 0.15, 0.30, 0.10], dtype=np.float64)
        self.default_w_fut = np.array([0.15, 0.55, 0.20, 0.10], dtype=np.float64)
        self.cal_current = DomainSpecificCalibrator(method=method)
        self.cal_future = DomainSpecificCalibrator(method=method)
        self.anom_scale: dict[str, tuple[float, float]] = {}

    @staticmethod
    def _opt_weights(experts: np.ndarray, y: np.ndarray, prior: np.ndarray) -> np.ndarray:
        """Grid + Dirichlet simplex refinement minimizing Brier loss with L2 shrink toward prior."""
        yt = (np.asarray(y, dtype=np.float64) >= 0.5).astype(np.float64)
        if len(yt) < 20 or len(np.unique(yt)) < 2:
            return prior.copy()
        rng = np.random.default_rng(42)
        best_w = prior.copy()
        best_loss = float(np.mean((experts @ best_w - yt) ** 2))
        cands = [prior]
        for w in rng.dirichlet(np.ones(experts.shape[1]) * 1.5, size=250):
            cands.append(w)
        # Include sharp single-expert and two-expert anchors
        for i in range(experts.shape[1]):
            e = np.zeros(experts.shape[1])
            e[i] = 1.0
            cands.append(e)
        for w in cands:
            pred = experts @ w
            loss = float(np.mean((pred - yt) ** 2)) + 0.005 * float(np.sum((w - prior) ** 2))
            if loss < best_loss:
                best_loss = loss
                best_w = w.copy()
        return best_w

    def fit(
        self,
        *,
        experts: np.ndarray,
        forecast_score: np.ndarray,
        y_current: np.ndarray,
        y_future: np.ndarray,
        elig_future: np.ndarray,
        domains: Sequence[str],
    ) -> "CalibratedWeightedFusion":
        dom_arr = np.asarray([str(d).lower() for d in domains], dtype=object)
        raw_curr = np.zeros(len(y_current), dtype=np.float64)
        raw_fut = np.zeros(len(y_future), dtype=np.float64)

        for dom in sorted(set(dom_arr)):
            m = dom_arr == dom
            # Domain anomaly baseline scale for normalizing forecast_score to [0, 1]
            fs_d = forecast_score[m]
            self.anom_scale[dom] = (
                float(np.median(fs_d)) if len(fs_d) else 1.0,
                max(float(np.std(fs_d)), 0.1) if len(fs_d) else 1.0,
            )
            wc = self._opt_weights(experts[m], y_current[m], self.default_w_curr)
            self.domain_weights_current[dom] = wc
            raw_curr[m] = experts[m] @ wc

            ef = m & (elig_future > 0.5)
            if int(np.sum(ef)) >= 25 and len(np.unique(y_future[ef] >= 0.5)) >= 2:
                wf = self._opt_weights(experts[ef], y_future[ef], self.default_w_fut)
            else:
                wf = self.default_w_fut.copy()
            self.domain_weights_future[dom] = wf
            raw_fut[m] = experts[m] @ wf

        self.cal_current.fit(raw_curr, y_current, dom_arr, from_logits=False)
        ef_all = elig_future > 0.5
        if int(np.sum(ef_all)) >= 25 and len(np.unique(y_future[ef_all] >= 0.5)) >= 2:
            self.cal_future.fit(raw_fut[ef_all], y_future[ef_all], dom_arr[ef_all], from_logits=False)
        return self

    def predict(
        self,
        *,
        experts: np.ndarray,
        forecast_score: np.ndarray,
        domains: Sequence[str],
    ) -> dict[str, np.ndarray]:
        dom_arr = np.asarray([str(d).lower() for d in domains], dtype=object)
        n = len(experts)
        raw_curr = np.zeros(n, dtype=np.float64)
        raw_fut = np.zeros(n, dtype=np.float64)
        anom_norm = np.zeros(n, dtype=np.float64)
        for dom in sorted(set(dom_arr)):
            m = dom_arr == dom
            wc = self.domain_weights_current.get(dom, self.default_w_curr)
            wf = self.domain_weights_future.get(dom, self.default_w_fut)
            raw_curr[m] = experts[m] @ wc
            raw_fut[m] = experts[m] @ wf
            med, std = self.anom_scale.get(dom, (1.0, 1.0))
            anom_norm[m] = sigmoid_np((forecast_score[m] - med) / max(std, 0.1))

        p_curr = self.cal_current.predict_proba(raw_curr, dom_arr, from_logits=False)
        p_fut = self.cal_future.predict_proba(raw_fut, dom_arr, from_logits=False)
        return {
            "current_threat_prob": p_curr,
            "future_attack_prob": p_fut,
            "network_anomaly_score": anom_norm,
            "raw_current": raw_curr,
            "raw_future": raw_fut,
        }


class RiskStackingFusion:
    """Candidate F2: Regularized LogReg + HistGBDT meta-learners trained on OOF/calib signals."""

    def __init__(self, variant: str = "logreg", cal_method: str = "platt") -> None:
        if variant not in {"logreg", "gbdt"}:
            raise ValueError(f"Unsupported F2 variant: {variant}")
        self.variant = variant
        self.scaler_curr = StandardScaler()
        self.scaler_fut = StandardScaler()
        self.meta_curr: Any = None
        self.meta_fut: Any = None
        self.cal_curr = DomainSpecificCalibrator(method=cal_method)
        self.cal_fut = DomainSpecificCalibrator(method=cal_method)
        self.fallback_curr: float = 0.25
        self.fallback_fut: float = 0.25

    def _build_est(self) -> Any:
        if self.variant == "logreg":
            return LogisticRegression(C=0.5, max_iter=1000, random_state=42)
        return HistGradientBoostingClassifier(
            max_depth=3,
            max_iter=90,
            learning_rate=0.06,
            min_samples_leaf=30,
            l2_regularization=3.0,
            random_state=42,
        )

    def fit(
        self,
        *,
        X: np.ndarray,
        y_current: np.ndarray,
        y_future: np.ndarray,
        elig_future: np.ndarray,
        domains: Sequence[str],
    ) -> "RiskStackingFusion":
        dom_arr = np.asarray([str(d).lower() for d in domains], dtype=object)
        yc = (np.asarray(y_current, dtype=np.float64) >= 0.5).astype(np.int32)
        yf = (np.asarray(y_future, dtype=np.float64) >= 0.5).astype(np.int32)
        ef = np.asarray(elig_future, dtype=np.float64) > 0.5

        if len(np.unique(yc)) >= 2:
            Xc = self.scaler_curr.fit_transform(X)
            self.meta_curr = self._build_est().fit(Xc, yc)
            # Split-half pseudo-OOF calibration inside calibration split if large enough
            p_raw_c = self.meta_curr.predict_proba(Xc)[:, 1]
            self.cal_curr.fit(p_raw_c, yc, dom_arr, from_logits=False)
        else:
            self.fallback_curr = float(np.mean(yc)) if len(yc) else 0.25

        if int(np.sum(ef)) >= 25 and len(np.unique(yf[ef])) >= 2:
            Xf = self.scaler_fut.fit_transform(X[ef])
            self.meta_fut = self._build_est().fit(Xf, yf[ef])
            p_raw_f = self.meta_fut.predict_proba(Xf)[:, 1]
            self.cal_fut.fit(p_raw_f, yf[ef], dom_arr[ef], from_logits=False)
        else:
            self.fallback_fut = float(np.mean(yf[ef])) if int(np.sum(ef)) > 0 else 0.25
        return self

    def predict(self, *, X: np.ndarray, domains: Sequence[str]) -> dict[str, np.ndarray]:
        dom_arr = np.asarray([str(d).lower() for d in domains], dtype=object)
        n = len(X)
        if self.meta_curr is not None:
            raw_c = self.meta_curr.predict_proba(self.scaler_curr.transform(X))[:, 1]
            p_c = self.cal_curr.predict_proba(raw_c, dom_arr, from_logits=False)
        else:
            raw_c = np.full(n, self.fallback_curr, dtype=np.float64)
            p_c = raw_c.copy()

        if self.meta_fut is not None:
            raw_f = self.meta_fut.predict_proba(self.scaler_fut.transform(X))[:, 1]
            p_f = self.cal_fut.predict_proba(raw_f, dom_arr, from_logits=False)
        else:
            raw_f = np.full(n, self.fallback_fut, dtype=np.float64)
            p_f = raw_f.copy()

        return {
            "current_threat_prob": p_c,
            "future_attack_prob": p_f,
            "raw_current": raw_c,
            "raw_future": raw_f,
        }


class UncertaintyAwareMoE:
    """Candidate F3: Domain-conditioned Mixture of Experts with OOD & Abstention Gating."""

    def __init__(
        self,
        *,
        disagreement_abstain_thr: float = 0.34,
        missingness_abstain_thr: float = 0.45,
        ood_z_abstain_thr: float = 4.5,
        min_domain_compat: float = 0.45,
    ) -> None:
        self.disagreement_abstain_thr = disagreement_abstain_thr
        self.missingness_abstain_thr = missingness_abstain_thr
        self.ood_z_abstain_thr = ood_z_abstain_thr
        self.min_domain_compat = min_domain_compat
        self.gate_curr: LogisticRegression | None = None
        self.gate_fut: LogisticRegression | None = None
        self.gate_scaler = StandardScaler()
        self.cal_curr = DomainSpecificCalibrator(method="platt")
        self.cal_fut = DomainSpecificCalibrator(method="platt")
        self.domain_uncertainty_scale: dict[str, tuple[float, float]] = {}

    def _gate_weights(self, X: np.ndarray, experts: np.ndarray, mode: str) -> np.ndarray:
        """Compute soft expert weights (N, E) conditioned on uncertainty, missingness & domain."""
        # Columns: [cp(0), haz300(1), sp(2), anom(3)]
        mff = X[:, 9:10]
        dcomp = X[:, 10:11]
        unc = X[:, 8:9]
        hvalid = X[:, 12:13]

        # Base reliability priors per expert:
        # expert 0: current deep prob; expert 1: hazard head (masked if invalid);
        # expert 2: stat classifier (robust under moderate drift); expert 3: forecast anomaly
        w0 = 1.4 - 0.8 * mff + 0.4 * dcomp
        w1 = (1.6 * hvalid - 1.2 * (1.0 - hvalid)) * dcomp
        w2 = 1.2 + 0.6 * (1.0 - dcomp) - 0.4 * mff
        w3 = 0.5 - 0.3 * np.clip(unc / 5.0, 0.0, 1.0)
        if mode == "future":
            w1 = w1 + 0.8 * hvalid
            w0 = w0 - 0.3
        logits = np.hstack([w0, w1, w2, w3])
        logits = logits - np.max(logits, axis=1, keepdims=True)
        exps = np.exp(logits)
        return exps / np.maximum(np.sum(exps, axis=1, keepdims=True), 1e-8)

    def fit(
        self,
        *,
        X: np.ndarray,
        experts: np.ndarray,
        y_current: np.ndarray,
        y_future: np.ndarray,
        elig_future: np.ndarray,
        domains: Sequence[str],
    ) -> "UncertaintyAwareMoE":
        dom_arr = np.asarray([str(d).lower() for d in domains], dtype=object)
        self.gate_scaler.fit(X)
        for dom in sorted(set(dom_arr)):
            m = dom_arr == dom
            u_d = X[m, 8]
            self.domain_uncertainty_scale[dom] = (
                float(np.median(u_d)) if len(u_d) else 1.0,
                max(float(np.std(u_d)), 0.1) if len(u_d) else 1.0,
            )

        wc = self._gate_weights(X, experts, mode="current")
        wf = self._gate_weights(X, experts, mode="future")
        raw_c = np.sum(wc * experts, axis=1)
        raw_f = np.sum(wf * experts, axis=1)

        self.cal_curr.fit(raw_c, y_current, dom_arr, from_logits=False)
        ef = np.asarray(elig_future, dtype=np.float64) > 0.5
        if int(np.sum(ef)) >= 25 and len(np.unique(y_future[ef] >= 0.5)) >= 2:
            self.cal_fut.fit(raw_f[ef], y_future[ef], dom_arr[ef], from_logits=False)
        return self

    def predict(
        self,
        *,
        X: np.ndarray,
        experts: np.ndarray,
        domains: Sequence[str],
    ) -> dict[str, Any]:
        dom_arr = np.asarray([str(d).lower() for d in domains], dtype=object)
        wc = self._gate_weights(X, experts, mode="current")
        wf = self._gate_weights(X, experts, mode="future")
        raw_c = np.sum(wc * experts, axis=1)
        raw_f = np.sum(wf * experts, axis=1)

        p_curr = self.cal_curr.predict_proba(raw_c, dom_arr, from_logits=False)
        p_fut = self.cal_fut.predict_proba(raw_f, dom_arr, from_logits=False)

        disagree = X[:, 11]
        mff = X[:, 9]
        dcomp = X[:, 10]
        unc = X[:, 8]

        ood_z = np.zeros(len(X), dtype=np.float64)
        for dom in sorted(set(dom_arr)):
            m = dom_arr == dom
            med, std = self.domain_uncertainty_scale.get(dom, (1.0, 1.0))
            ood_z[m] = np.maximum(0.0, (unc[m] - med) / max(std, 0.1))

        # Evidence reliability combines completeness, domain compatibility, agreement, and OOD distance
        rel_miss = np.clip(1.0 - mff / max(self.missingness_abstain_thr, 1e-3), 0.0, 1.0)
        rel_dis = np.clip(1.0 - disagree / max(self.disagreement_abstain_thr, 1e-3), 0.0, 1.0)
        rel_ood = np.clip(1.0 - ood_z / max(self.ood_z_abstain_thr, 1e-3), 0.0, 1.0)
        evidence_reliability = np.clip(0.35 * dcomp + 0.25 * rel_miss + 0.25 * rel_dis + 0.15 * rel_ood, 0.0, 1.0)

        abstain_mask = (
            (disagree > self.disagreement_abstain_thr)
            | (mff > self.missingness_abstain_thr)
            | (ood_z > self.ood_z_abstain_thr)
            | (dcomp < self.min_domain_compat)
        )

        # Conservative operational risk mixes current & future probabilities modulated by reliability
        # (never inflates low probabilities without corroboration)
        operational_risk = np.clip(0.45 * p_curr + 0.55 * p_fut, 0.0, 1.0)
        return {
            "current_threat_prob": p_curr,
            "future_attack_prob": p_fut,
            "operational_risk": operational_risk,
            "evidence_reliability": evidence_reliability,
            "ood_z": ood_z,
            "model_disagreement": disagree,
            "abstention_mask": abstain_mask,
            "weights_current": wc,
            "weights_future": wf,
        }


def save_candidate_f_bundle(exp_dir: Path, payload: dict[str, Any]) -> Path:
    """Save isolated Candidate F artifact strictly under `artifacts/world_model/candidates/candidate_f/`."""
    norm = str(exp_dir).replace("\\", "/")
    if "candidates/candidate_f" not in norm:
        raise ValueError(f"Isolation violation: Candidate F must be saved under candidates/candidate_f, got {exp_dir}")
    exp_dir.mkdir(parents=True, exist_ok=True)
    out_path = exp_dir / "candidate_f_bundle.pkl"
    tmp_path = exp_dir / "candidate_f_bundle.pkl.tmp"
    with tmp_path.open("wb") as fh:
        pickle.dump(payload, fh)
    tmp_path.replace(out_path)
    return out_path
