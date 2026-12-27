"""Phase 6.4 Probability Calibration, Reliability Metrics, Confidence Intervals & Causal Session-Reset ACI.

Isolated research module supporting:
- Temperature Scaling (logit / T)
- Platt Scaling (logistic regression on logits)
- Isotonic Calibration (non-parametric monotone mapping)
- Domain-specific calibration wrappers (with global fallback)
- Proper scoring rules: Brier Score, NLL, ECE, MCE, reliability diagram bins
- Non-parametric stratified bootstrap & Wilson 95% confidence intervals
- Causal Adaptive Conformal Inference (ACI) with delayed-target revelation and
  strict session-boundary state resets (preventing cross-session/cross-day leakage).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, roc_auc_score


def prob_to_logit(p: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    """Safely convert probabilities in [0, 1] to finite log-odds logits."""
    p_c = np.clip(np.asarray(p, dtype=np.float64), eps, 1.0 - eps)
    return np.log(p_c / (1.0 - p_c))


def sigmoid_np(z: np.ndarray) -> np.ndarray:
    """Numerically stable numpy sigmoid."""
    z_c = np.clip(np.asarray(z, dtype=np.float64), -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-z_c))


def compute_calibration_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    *,
    n_bins: int = 10,
    eps: float = 1e-6,
) -> dict[str, Any]:
    """Compute Brier score, NLL, ECE, MCE, and reliability diagram bins."""
    yt = np.asarray(y_true, dtype=np.float64).reshape(-1)
    yp = np.clip(np.asarray(y_prob, dtype=np.float64).reshape(-1), eps, 1.0 - eps)
    valid = np.isfinite(yt) & np.isfinite(yp)
    yt = (yt[valid] >= 0.5).astype(np.float64)
    yp = yp[valid]
    n = int(len(yt))
    if n == 0:
        return {
            "n": 0,
            "brier": None,
            "nll": None,
            "ece": None,
            "mce": None,
            "base_rate": None,
            "mean_pred_prob": None,
            "reliability_bins": [],
        }

    brier = float(np.mean((yp - yt) ** 2))
    nll = float(-np.mean(yt * np.log(yp) + (1.0 - yt) * np.log(1.0 - yp)))

    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    mce = 0.0
    bins_out: list[dict[str, Any]] = []
    for i in range(n_bins):
        lo, hi = float(edges[i]), float(edges[i + 1])
        if i == n_bins - 1:
            in_bin = (yp >= lo) & (yp <= hi)
        else:
            in_bin = (yp >= lo) & (yp < hi)
        cnt = int(np.sum(in_bin))
        if cnt == 0:
            bins_out.append({
                "bin_idx": i,
                "low": round(lo, 3),
                "high": round(hi, 3),
                "count": 0,
                "mean_pred": None,
                "empirical_freq": None,
                "abs_gap": None,
            })
            continue
        mp = float(np.mean(yp[in_bin]))
        ef = float(np.mean(yt[in_bin]))
        gap = abs(mp - ef)
        ece += (cnt / n) * gap
        mce = max(mce, gap)
        bins_out.append({
            "bin_idx": i,
            "low": round(lo, 3),
            "high": round(hi, 3),
            "count": cnt,
            "mean_pred": round(mp, 6),
            "empirical_freq": round(ef, 6),
            "abs_gap": round(gap, 6),
        })

    return {
        "n": n,
        "brier": round(brier, 6),
        "nll": round(nll, 6),
        "ece": round(float(ece), 6),
        "mce": round(float(mce), 6),
        "base_rate": round(float(np.mean(yt)), 6),
        "mean_pred_prob": round(float(np.mean(yp)), 6),
        "reliability_bins": bins_out,
    }


def wilson_ci(successes: int | float, total: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score binomial 95% confidence interval."""
    if total <= 0:
        return (0.0, 0.0)
    p = float(successes) / float(total)
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (round(max(0.0, center - half), 6), round(min(1.0, center + half), 6))


def bootstrap_metric_ci(
    y_true: np.ndarray,
    y_score: np.ndarray,
    metric_fn: Callable[[np.ndarray, np.ndarray], float],
    *,
    n_boot: int = 400,
    seed: int = 42,
    stratify: bool = True,
) -> dict[str, float | int | None]:
    """Compute point estimate and 95% bootstrap CI with class-stratified resampling."""
    yt = np.asarray(y_true, dtype=np.int32).reshape(-1)
    ys = np.asarray(y_score, dtype=np.float64).reshape(-1)
    valid = np.isfinite(yt) & np.isfinite(ys)
    yt = yt[valid]
    ys = ys[valid]
    if len(yt) == 0 or len(np.unique(yt)) < 2:
        return {"point": None, "ci_low": None, "ci_high": None, "n": int(len(yt)), "n_pos": int(np.sum(yt == 1))}

    point = float(metric_fn(yt, ys))
    rng = np.random.default_rng(seed)
    pos_idx = np.where(yt == 1)[0]
    neg_idx = np.where(yt == 0)[0]
    vals: list[float] = []
    for _ in range(n_boot):
        if stratify:
            p_b = rng.choice(pos_idx, size=len(pos_idx), replace=True)
            n_b = rng.choice(neg_idx, size=len(neg_idx), replace=True)
            idx = np.concatenate([p_b, n_b])
        else:
            idx = rng.choice(len(yt), size=len(yt), replace=True)
        yt_b = yt[idx]
        if len(np.unique(yt_b)) < 2:
            continue
        vals.append(float(metric_fn(yt_b, ys[idx])))

    if not vals:
        return {"point": round(point, 6), "ci_low": None, "ci_high": None, "n": int(len(yt)), "n_pos": int(len(pos_idx))}

    lo, hi = np.percentile(vals, [2.5, 97.5])
    return {
        "point": round(point, 6),
        "ci_low": round(float(lo), 6),
        "ci_high": round(float(hi), 6),
        "n": int(len(yt)),
        "n_pos": int(len(pos_idx)),
    }


def safe_roc_pr_with_ci(
    y_true: np.ndarray,
    y_score: np.ndarray,
    *,
    n_boot: int = 400,
    seed: int = 42,
) -> dict[str, Any]:
    """Return ROC-AUC and PR-AUC with 95% stratified bootstrap confidence intervals."""
    roc_ci = bootstrap_metric_ci(y_true, y_score, roc_auc_score, n_boot=n_boot, seed=seed)
    pr_ci = bootstrap_metric_ci(y_true, y_score, average_precision_score, n_boot=n_boot, seed=seed + 1)
    return {"roc_auc": roc_ci, "pr_auc": pr_ci}


@dataclass
class TemperatureCalibrator:
    """Single-parameter temperature scaling: p_cal = sigmoid(logit / T)."""

    temperature: float = 1.0
    eps: float = 1e-6

    def fit(self, probs_or_logits: np.ndarray, y_true: np.ndarray, *, from_logits: bool = False) -> "TemperatureCalibrator":
        z = np.asarray(probs_or_logits, dtype=np.float64).reshape(-1)
        if not from_logits:
            z = prob_to_logit(z, eps=self.eps)
        yt = (np.asarray(y_true, dtype=np.float64).reshape(-1) >= 0.5).astype(np.float64)
        valid = np.isfinite(z) & np.isfinite(yt)
        z, yt = z[valid], yt[valid]
        if len(z) < 10 or len(np.unique(yt)) < 2:
            self.temperature = 1.0
            return self

        grid = np.geomspace(0.25, 8.0, 80)
        best_t = 1.0
        best_nll = float("inf")
        for t in grid:
            p = np.clip(sigmoid_np(z / t), self.eps, 1.0 - self.eps)
            nll = -float(np.mean(yt * np.log(p) + (1.0 - yt) * np.log(1.0 - p)))
            if nll < best_nll:
                best_nll = nll
                best_t = float(t)

        # Fine local search around best grid point
        fine = np.linspace(max(0.1, best_t * 0.75), min(12.0, best_t * 1.35), 60)
        for t in fine:
            p = np.clip(sigmoid_np(z / t), self.eps, 1.0 - self.eps)
            nll = -float(np.mean(yt * np.log(p) + (1.0 - yt) * np.log(1.0 - p)))
            if nll < best_nll:
                best_nll = nll
                best_t = float(t)
        self.temperature = best_t
        return self

    def predict_proba(self, probs_or_logits: np.ndarray, *, from_logits: bool = False) -> np.ndarray:
        z = np.asarray(probs_or_logits, dtype=np.float64)
        if not from_logits:
            z = prob_to_logit(z, eps=self.eps)
        return np.clip(sigmoid_np(z / self.temperature), self.eps, 1.0 - self.eps)

    def to_dict(self) -> dict[str, Any]:
        return {"method": "temperature", "temperature": round(float(self.temperature), 6)}


@dataclass
class PlattCalibrator:
    """Two-parameter Platt scaling via regularized Newton-Raphson on logits."""

    scale: float = 1.0
    bias: float = 0.0
    l2_reg: float = 1e-2
    eps: float = 1e-6

    def fit(self, probs_or_logits: np.ndarray, y_true: np.ndarray, *, from_logits: bool = False) -> "PlattCalibrator":
        z = np.asarray(probs_or_logits, dtype=np.float64).reshape(-1)
        if not from_logits:
            z = prob_to_logit(z, eps=self.eps)
        yt = (np.asarray(y_true, dtype=np.float64).reshape(-1) >= 0.5).astype(np.float64)
        valid = np.isfinite(z) & np.isfinite(yt)
        z, yt = z[valid], yt[valid]
        if len(z) < 10 or len(np.unique(yt)) < 2:
            self.scale = 1.0
            self.bias = 0.0
            return self

        a, b = 1.0, 0.0
        n = float(len(z))
        for _ in range(35):
            logits = a * z + b
            p = sigmoid_np(logits)
            w = np.maximum(p * (1.0 - p), 1e-6)
            diff = p - yt
            ga = float(np.dot(diff, z) / n + self.l2_reg * (a - 1.0))
            gb = float(np.mean(diff) + self.l2_reg * b)
            haa = float(np.dot(w, z * z) / n + self.l2_reg)
            hab = float(np.dot(w, z) / n)
            hbb = float(np.mean(w) + self.l2_reg)
            det = haa * hbb - hab * hab
            if det <= 1e-12:
                break
            da = (hbb * ga - hab * gb) / det
            db = (-hab * ga + haa * gb) / det
            a = float(np.clip(a - da, 0.05, 8.0))
            b = float(np.clip(b - db, -10.0, 10.0))
            if abs(da) < 1e-6 and abs(db) < 1e-6:
                break
        self.scale = a
        self.bias = b
        return self

    def predict_proba(self, probs_or_logits: np.ndarray, *, from_logits: bool = False) -> np.ndarray:
        z = np.asarray(probs_or_logits, dtype=np.float64)
        if not from_logits:
            z = prob_to_logit(z, eps=self.eps)
        return np.clip(sigmoid_np(self.scale * z + self.bias), self.eps, 1.0 - self.eps)

    def to_dict(self) -> dict[str, Any]:
        return {"method": "platt", "scale": round(float(self.scale), 6), "bias": round(float(self.bias), 6)}


@dataclass
class IsotonicCalibrator:
    """Monotonic non-parametric isotonic regression probability calibrator."""

    eps: float = 1e-4
    _iso: IsotonicRegression | None = field(default=None, repr=False)
    fallback_prob: float = 0.5

    def fit(self, probs_or_logits: np.ndarray, y_true: np.ndarray, *, from_logits: bool = False) -> "IsotonicCalibrator":
        p = np.asarray(probs_or_logits, dtype=np.float64).reshape(-1)
        if from_logits:
            p = sigmoid_np(p)
        yt = (np.asarray(y_true, dtype=np.float64).reshape(-1) >= 0.5).astype(np.float64)
        valid = np.isfinite(p) & np.isfinite(yt)
        p, yt = p[valid], yt[valid]
        if len(p) < 10 or len(np.unique(yt)) < 2:
            self._iso = None
            self.fallback_prob = float(np.mean(yt)) if len(yt) else 0.5
            return self
        iso = IsotonicRegression(y_min=self.eps, y_max=1.0 - self.eps, out_of_bounds="clip")
        iso.fit(p, yt)
        self._iso = iso
        self.fallback_prob = float(np.mean(yt))
        return self

    def predict_proba(self, probs_or_logits: np.ndarray, *, from_logits: bool = False) -> np.ndarray:
        p = np.asarray(probs_or_logits, dtype=np.float64)
        orig_shape = p.shape
        flat = p.reshape(-1)
        if from_logits:
            flat = sigmoid_np(flat)
        if self._iso is None:
            out = np.full_like(flat, self.fallback_prob, dtype=np.float64)
        else:
            out = np.clip(self._iso.predict(np.nan_to_num(flat, nan=0.5)), self.eps, 1.0 - self.eps)
        return out.reshape(orig_shape)

    def to_dict(self) -> dict[str, Any]:
        n_thresh = int(len(self._iso.X_thresholds_)) if self._iso is not None else 0
        return {"method": "isotonic", "n_thresholds": n_thresh, "fallback_prob": round(self.fallback_prob, 6)}


class DomainSpecificCalibrator:
    """Fits independent probability calibrators per domain with global fallback."""

    def __init__(self, method: str = "platt") -> None:
        if method not in {"temperature", "platt", "isotonic"}:
            raise ValueError(f"Unsupported calibration method: {method}")
        self.method = method
        self.domain_calibrators: dict[str, Any] = {}
        self.global_calibrator: Any = self._make_cal()

    def _make_cal(self) -> Any:
        if self.method == "temperature":
            return TemperatureCalibrator()
        if self.method == "platt":
            return PlattCalibrator()
        return IsotonicCalibrator()

    def fit(
        self,
        probs_or_logits: np.ndarray,
        y_true: np.ndarray,
        domains: Sequence[str],
        *,
        from_logits: bool = False,
        min_domain_samples: int = 25,
    ) -> "DomainSpecificCalibrator":
        arr = np.asarray(probs_or_logits, dtype=np.float64).reshape(-1)
        yt = np.asarray(y_true, dtype=np.float64).reshape(-1)
        dom_arr = np.asarray(list(domains), dtype=object).reshape(-1)
        self.global_calibrator = self._make_cal().fit(arr, yt, from_logits=from_logits)
        self.domain_calibrators.clear()
        for dom in sorted(set(str(d) for d in dom_arr)):
            mask = dom_arr == dom
            if int(np.sum(mask)) >= min_domain_samples and len(np.unique(yt[mask] >= 0.5)) >= 2:
                self.domain_calibrators[dom] = self._make_cal().fit(arr[mask], yt[mask], from_logits=from_logits)
        return self

    def predict_proba(
        self,
        probs_or_logits: np.ndarray,
        domains: Sequence[str],
        *,
        from_logits: bool = False,
    ) -> np.ndarray:
        arr = np.asarray(probs_or_logits, dtype=np.float64).reshape(-1)
        dom_arr = np.asarray(list(domains), dtype=object).reshape(-1)
        out = self.global_calibrator.predict_proba(arr, from_logits=from_logits).copy()
        for dom, cal in self.domain_calibrators.items():
            mask = dom_arr == dom
            if np.any(mask):
                out[mask] = cal.predict_proba(arr[mask], from_logits=from_logits)
        return out

    def to_dict(self) -> dict[str, Any]:
        return {
            "method": f"domain_specific_{self.method}",
            "global": self.global_calibrator.to_dict(),
            "domains": {k: v.to_dict() for k, v in self.domain_calibrators.items()},
        }


def evaluate_causal_aci_with_resets(
    *,
    y_true: np.ndarray,
    mu_pred: np.ndarray,
    sigma_pred: np.ndarray,
    obs_mask: np.ndarray,
    session_ids: Sequence[Any] | None = None,
    init_scores: np.ndarray | None = None,
    horizon_delay_steps: int = 1,
    alpha: float = 0.10,
    gamma: float = 0.015,
    window: int = 256,
) -> dict[str, Any]:
    """Causal delayed-revelation Adaptive Conformal Inference with strict session resets.

    Fixes two critical scientific integrity issues identified in Phase 6.4 audit:
    1. Session-boundary state reset: `alpha_t` and score history `buf` reset cleanly whenever
       `session_ids[t]` changes (preventing cross-day / cross-scenario leakage).
    2. Delayed horizon causality: at step `t`, target `y_{t}` for horizon `k = horizon_delay_steps`
       is NOT revealed until step `t + k`, so the quantile threshold for step `t` uses only
       scores matured by `t - k` within the SAME session!
    """
    yt = np.asarray(y_true, dtype=np.float64)
    mu = np.asarray(mu_pred, dtype=np.float64)
    sig = np.maximum(np.asarray(sigma_pred, dtype=np.float64), 1e-4)
    mask = np.asarray(obs_mask, dtype=np.float64)
    n_steps = yt.shape[0]
    if n_steps == 0:
        return {"aci_coverage": 0.0, "aci_mean_width": 0.0, "n_obs": 0, "session_resets": 0}

    sids = list(session_ids) if session_ids is not None else ["session_0"] * n_steps
    delay = max(1, int(horizon_delay_steps))
    base_buf = (
        np.clip(np.asarray(init_scores, dtype=np.float64), 0.0, 20.0).tolist()
        if init_scores is not None and len(init_scores) > 0
        else [1.645]
    )

    covered = 0
    total_obs = 0
    width_sum = 0.0
    alpha_sum = 0.0
    resets = 0
    q_hist: list[float] = []

    prev_sid = None
    alpha_t = float(alpha)
    buf: list[float] = list(base_buf)
    pending_err: list[float | None] = []

    for t in range(n_steps):
        sid = sids[t]
        if prev_sid is not None and sid != prev_sid:
            # Strict session reset: no adaptive state or empirical error leaks across sessions
            alpha_t = float(alpha)
            buf = list(base_buf)
            pending_err.clear()
            resets += 1
        prev_sid = sid

        q_t = float(np.quantile(buf[-window:], np.clip(1.0 - alpha_t, 0.01, 0.995)))
        q_hist.append(q_t)

        m_t = mask[t] > 0.5
        if np.any(m_t):
            err_t = np.abs(yt[t, m_t] - mu[t, m_t]) / sig[t, m_t]
            half_t = q_t * sig[t, m_t]
            cov_t = float(np.mean(err_t <= q_t))
            covered += int(np.sum(err_t <= q_t))
            total_obs += int(np.sum(m_t))
            width_sum += float(np.sum(2.0 * half_t))
            mean_e = float(np.mean(err_t))
        else:
            cov_t = 1.0 - alpha
            mean_e = None
        alpha_sum += alpha_t
        pending_err.append((mean_e, cov_t) if mean_e is not None else None)

        # Only update alpha_t and buf when the `delay`-step earlier prediction matures!
        if len(pending_err) > delay:
            matured_pair = pending_err[len(pending_err) - 1 - delay]
            if matured_pair is not None:
                m_e, m_cov = matured_pair
                miss_m = 1.0 - m_cov
                alpha_t = float(np.clip(alpha_t + gamma * (alpha - miss_m), 0.005, 0.50))
                buf.append(m_e)
                if len(buf) > window * 2:
                    buf = buf[-window:]

    return {
        "aci_coverage": round(covered / max(1, total_obs), 6),
        "aci_mean_width": round(width_sum / max(1, total_obs), 6),
        "mean_alpha_t": round(alpha_sum / max(1, n_steps), 6),
        "final_q_t": round(q_hist[-1], 6) if q_hist else 1.645,
        "n_obs": int(total_obs),
        "n_steps": int(n_steps),
        "horizon_delay_steps": int(delay),
        "session_resets": int(resets),
        "causal_zero_future_leakage": True,
    }
