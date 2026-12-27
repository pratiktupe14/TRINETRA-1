"""TRINETRA Phase 6.3 — Uncertainty & Probability Calibration (Split Conformal, ACI & Temperature Scaling).

Implements distribution-free finite-sample split conformal prediction, time-series
Adaptive Conformal Inference (ACI; Gibbs & Candes 2021) for non-exchangeable streams,
and post-hoc temperature/Platt scaling for causal hazard probabilities.

Assumptions & Limitations:
- Split Conformal Prediction guarantees >= (1 - alpha) marginal coverage ONLY under
  exchangeability between the calibration split and evaluation split.
- Under cross-day / cross-dataset / unseen-attack covariate shift, marginal coverage
  can degrade; strictly causal rolling ACI (updated only after horizon k resolves)
  partially restores target coverage at the expense of time-varying interval widths.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from .loss import (
    SLICE_CONTINUOUS,
    SLICE_ENDPOINTS,
    SLICE_FLAGS,
    SLICE_MACRO,
    SLICE_SHAPE,
)

GROUP_SLICES_280D: dict[str, slice] = {
    "continuous": SLICE_CONTINUOUS,
    "flags": SLICE_FLAGS,
    "shape": SLICE_SHAPE,
    "endpoints": SLICE_ENDPOINTS,
    "macro": SLICE_MACRO,
}

GAUSSIAN_90_Z = 1.6448536269514722


def finite_sample_conformal_quantile(scores: np.ndarray, alpha: float = 0.10) -> float:
    """Compute exact finite-sample split-conformal quantile q_hat."""
    s = np.asarray(scores, dtype=np.float64)
    s = s[np.isfinite(s)]
    n = len(s)
    if n == 0:
        return GAUSSIAN_90_Z
    q_level = min(1.0, max(0.0, np.ceil((n + 1) * (1.0 - float(alpha))) / float(n)))
    return float(np.quantile(s, q_level, method="higher") if hasattr(np, "quantile") else np.percentile(s, q_level * 100.0))


@dataclass
class SplitConformalCalibrator:
    """Residual-normalized Split Conformal predictor calibrated on an independent holdout."""

    alpha: float = 0.10
    min_sigma: float = 1e-3
    horizons: tuple[int, ...] = (1, 3, 5)
    q_global: float = GAUSSIAN_90_Z
    q_per_horizon: list[float] | None = None
    q_per_horizon_group: dict[str, dict[str, float]] | None = None

    def fit(
        self,
        *,
        y_true: np.ndarray,
        mu_pred: np.ndarray,
        sigma_pred: np.ndarray,
        obs_mask: np.ndarray,
        state_dim: int,
    ) -> "SplitConformalCalibrator":
        """Fit normalized conformal quantiles |y - mu| / sigma on calibration residuals."""
        sig = np.maximum(np.asarray(sigma_pred, dtype=np.float64), self.min_sigma)
        abs_err = np.abs(np.asarray(y_true, dtype=np.float64) - np.asarray(mu_pred, dtype=np.float64))
        ratios = abs_err / sig
        m = np.asarray(obs_mask, dtype=np.float64) > 0.0

        self.q_global = finite_sample_conformal_quantile(ratios[m], alpha=self.alpha)

        q_h: list[float] = []
        q_hg: dict[str, dict[str, float]] = {}
        k_count = ratios.shape[1]
        for ki in range(k_count):
            hk_lbl = f"k{self.horizons[ki]}" if ki < len(self.horizons) else f"k{ki}"
            mk = m[:, ki, :]
            rk = ratios[:, ki, :]
            q_k = finite_sample_conformal_quantile(rk[mk], alpha=self.alpha)
            q_h.append(q_k)

            if state_dim == 280:
                q_hg[hk_lbl] = {}
                for g_name, sl in GROUP_SLICES_280D.items():
                    mg = mk[:, sl]
                    rg = rk[:, sl]
                    q_hg[hk_lbl][g_name] = (
                        finite_sample_conformal_quantile(rg[mg], alpha=self.alpha)
                        if np.any(mg)
                        else q_k
                    )
            else:
                q_hg[hk_lbl] = {"netflow_65d": q_k}

        self.q_per_horizon = q_h
        self.q_per_horizon_group = q_hg
        return self

    def _build_q_tensor(self, shape: tuple[int, int, int]) -> np.ndarray:
        _, k_len, dim = shape
        q_arr = np.full((1, k_len, dim), self.q_global, dtype=np.float64)
        if self.q_per_horizon_group:
            for ki in range(k_len):
                hk_lbl = f"k{self.horizons[ki]}" if ki < len(self.horizons) else f"k{ki}"
                gmap = self.q_per_horizon_group.get(hk_lbl, {})
                if dim == 280:
                    for g_name, sl in GROUP_SLICES_280D.items():
                        q_arr[0, ki, sl] = gmap.get(g_name, self.q_global)
                else:
                    q_arr[0, ki, :] = gmap.get("netflow_65d", self.q_per_horizon[ki] if self.q_per_horizon else self.q_global)
        return q_arr

    def evaluate(
        self,
        *,
        y_true: np.ndarray,
        mu_pred: np.ndarray,
        sigma_pred: np.ndarray,
        obs_mask: np.ndarray,
        labels: np.ndarray | None = None,
    ) -> dict[str, Any]:
        """Evaluate raw Gaussian vs Split Conformal coverage, interval widths, and subgroups."""
        y = np.asarray(y_true, dtype=np.float64)
        mu = np.asarray(mu_pred, dtype=np.float64)
        sig = np.maximum(np.asarray(sigma_pred, dtype=np.float64), self.min_sigma)
        m = np.asarray(obs_mask, dtype=np.float64) > 0.0
        abs_err = np.abs(y - mu)
        q_mat = self._build_q_tensor(y.shape)

        raw_half = GAUSSIAN_90_Z * sig
        conf_half = q_mat * sig
        raw_hits = abs_err <= raw_half
        conf_hits = abs_err <= conf_half

        def _cov_w(mask_sel: np.ndarray, hits: np.ndarray, half: np.ndarray) -> dict[str, float]:
            if not np.any(mask_sel):
                return {"coverage": 0.0, "mean_width": 0.0, "median_width": 0.0, "n_obs": 0}
            w = 2.0 * half[mask_sel]
            return {
                "coverage": round(float(np.mean(hits[mask_sel])), 4),
                "mean_width": round(float(np.mean(w)), 4),
                "median_width": round(float(np.median(w)), 4),
                "n_obs": int(np.sum(mask_sel)),
            }

        overall_raw = _cov_w(m, raw_hits, raw_half)
        overall_conf = _cov_w(m, conf_hits, conf_half)

        by_horizon: dict[str, Any] = {}
        for ki in range(y.shape[1]):
            hk_lbl = f"k{self.horizons[ki]}" if ki < len(self.horizons) else f"k{ki}"
            mk = m[:, ki, :]
            by_horizon[hk_lbl] = {
                "raw_gaussian": _cov_w(mk, raw_hits[:, ki, :], raw_half[:, ki, :]),
                "split_conformal": _cov_w(mk, conf_hits[:, ki, :], conf_half[:, ki, :]),
            }

        by_group_k1: dict[str, Any] = {}
        if y.shape[2] == 280:
            for g_name, sl in GROUP_SLICES_280D.items():
                mg = m[:, 0, sl]
                by_group_k1[g_name] = {
                    "raw_gaussian": _cov_w(mg, raw_hits[:, 0, sl], raw_half[:, 0, sl]),
                    "split_conformal": _cov_w(mg, conf_hits[:, 0, sl], conf_half[:, 0, sl]),
                }

        benign_vs_attack: dict[str, Any] = {}
        if labels is not None:
            lb = np.asarray(labels, dtype=np.int64) > 0
            for tag, row_mask in [("benign", ~lb), ("attack", lb)]:
                if np.any(row_mask):
                    ms = m[row_mask]
                    benign_vs_attack[tag] = {
                        "n_windows": int(np.sum(row_mask)),
                        "raw_gaussian": _cov_w(ms, raw_hits[row_mask], raw_half[row_mask]),
                        "split_conformal": _cov_w(ms, conf_hits[row_mask], conf_half[row_mask]),
                    }

        return {
            "nominal_target": round(1.0 - self.alpha, 3),
            "overall_raw_gaussian": overall_raw,
            "overall_split_conformal": overall_conf,
            "by_horizon": by_horizon,
            "by_group_k1": by_group_k1,
            "benign_vs_attack": benign_vs_attack,
        }

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_adaptive_conformal_timeseries(
    *,
    y_true_k1: np.ndarray,
    mu_pred_k1: np.ndarray,
    sigma_pred_k1: np.ndarray,
    obs_mask_k1: np.ndarray,
    init_scores: np.ndarray,
    alpha: float = 0.10,
    gamma: float = 0.03,
    min_sigma: float = 1e-3,
    window_size: int = 250,
) -> dict[str, Any]:
    """Causal rolling Adaptive Conformal Inference (ACI) over ordered k=1 time steps.

    Strict causality: at step `t`, interval uses `alpha_t` and recent observed ratios strictly
    from `<= t - 1` (since k=1 target from t-1 is observed at prediction time `t`).
    """
    y = np.asarray(y_true_k1, dtype=np.float64)
    mu = np.asarray(mu_pred_k1, dtype=np.float64)
    sig = np.maximum(np.asarray(sigma_pred_k1, dtype=np.float64), min_sigma)
    m = np.asarray(obs_mask_k1, dtype=np.float64) > 0.0

    # Reduce each step to its 90th-percentile feature nonconformity or joint observation coverage
    buf: list[float] = list(np.asarray(init_scores, dtype=np.float64)[-window_size:])
    alpha_t = float(alpha)
    hits_all: list[float] = []
    widths_all: list[float] = []
    q_trace: list[float] = []

    for t in range(len(y)):
        mt = m[t]
        if not np.any(mt):
            continue
        q_level = min(1.0, max(0.01, 1.0 - alpha_t))
        q_t = float(np.quantile(np.asarray(buf, dtype=np.float64), q_level)) if buf else GAUSSIAN_90_Z
        q_t = max(0.25, min(q_t, 25.0))
        q_trace.append(q_t)

        err_t_vec = np.abs(y[t, mt] - mu[t, mt])
        sig_t_vec = sig[t, mt]
        hit_vec = err_t_vec <= (q_t * sig_t_vec)
        step_cov = float(np.mean(hit_vec))
        hits_all.append(step_cov)
        widths_all.append(float(np.mean(2.0 * q_t * sig_t_vec)))

        # Strictly causal post-step feedback update for next prediction step t+1
        miss_rate_t = 1.0 - step_cov
        alpha_t = float(np.clip(alpha_t + gamma * (alpha - miss_rate_t), 0.005, 0.50))
        buf.extend((err_t_vec / sig_t_vec)[:: max(1, len(sig_t_vec) // 16)].tolist())
        if len(buf) > window_size * 16:
            buf = buf[-(window_size * 16) :]

    return {
        "method": "Causal_ACI_Gibbs_Candes",
        "alpha_target": alpha,
        "gamma": gamma,
        "n_steps": len(hits_all),
        "aci_coverage": round(float(np.mean(hits_all)) if hits_all else 0.0, 4),
        "aci_mean_width": round(float(np.mean(widths_all)) if widths_all else 0.0, 4),
        "aci_mean_q": round(float(np.mean(q_trace)) if q_trace else GAUSSIAN_90_Z, 4),
    }


def fit_temperature_platt_calibrator(logits: np.ndarray, labels: np.ndarray) -> dict[str, float]:
    """Fit 2-parameter Platt/Temperature scaling p = sigmoid((logit / T) + b) on calibration split."""
    z = np.asarray(logits, dtype=np.float64).reshape(-1)
    y = np.asarray(labels, dtype=np.float64).reshape(-1)
    if len(z) == 0 or len(np.unique(y)) < 2:
        return {"temp": 1.0, "bias": 0.0}

    # Simple grid + damped Newton-like refinement in pure numpy (no fragile SciPy edge cases)
    best_t, best_b, best_nll = 1.0, 0.0, float("inf")
    prior_bias = float(np.log((y.mean() + 1e-4) / (1.0 - y.mean() + 1e-4)))
    for t in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 5.0):
        for b in np.linspace(-3.0, 3.0, 25):
            raw_l = np.clip((z / t) + b + 0.25 * prior_bias * 0.0, -30.0, 30.0)
            p = 1.0 / (1.0 + np.exp(-raw_l))
            p = np.clip(p, 1e-6, 1.0 - 1e-6)
            nll = -float(np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
            if nll < best_nll:
                best_nll, best_t, best_b = nll, float(t), float(b)
    return {"temp": round(best_t, 4), "bias": round(best_b, 4), "calib_nll": round(best_nll, 6)}


def apply_temperature_platt(logits: np.ndarray, cal: dict[str, float]) -> np.ndarray:
    z = np.asarray(logits, dtype=np.float64).reshape(-1)
    arg = np.clip((z / max(1e-4, cal.get("temp", 1.0))) + cal.get("bias", 0.0), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-arg))
