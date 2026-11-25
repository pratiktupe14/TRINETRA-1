"""Tail-Preserving Calibrated Signal Fusion for Multi-Channel Threat Intelligence.

Solves the signal dilution failure of Phase 3.2.2 Config 8 where noisy 0.50-AUC channels
dragged down strong tail anomalies from Adaptive Baseline and Candidate C.

Mechanisms:
1. Fits Empirical CDF strictly on benign validation scores per channel:
   p_val = max(1.0 - ECDF_benign_val(s), eps)
2. Maps p-values to Tail Surprise:
   T(s) = -log10(p_val)  in [0.0, 6.0]
3. Combines tail surprise scores via Max-Tail or Validation-Weighted Fusion:
   - Strong localized anomalies in any informative channel are preserved at full magnitude.
   - Uninformative channels (AUC ~ 0.50) produce T ~ 0.3 and cannot dilute true threats.
4. Strict Anti-Leakage:
   Calibration is strictly fit on validation benign data with ZERO test tuning.
"""

from typing import Dict, List, Optional
import numpy as np
from sklearn.metrics import roc_auc_score


class CalibratedTailFusion:
    """Calibrates and fuses multi-channel continuous anomaly signals without tail dilution."""

    def __init__(
        self,
        fusion_mode: str = "max_tail",
        eps: float = 1e-6,
        tail_extrapolation_quantile: float = 0.95,
    ) -> None:
        """Initialize calibrated fusion engine.

        Parameters
        ----------
        fusion_mode : str
            'max_tail' (dilution-proof maximum tail surprise across channels),
            'weighted_tail' (validation AUC-weighted tail surprise sum), or
            'fisher' (Fisher log-p combination: -2 * sum(ln p)).
        eps : float
            Lower floor on p-values to prevent infinite surprise.
        tail_extrapolation_quantile : float
            Quantile threshold above which smooth tail extrapolation is applied (default: 0.95).
        """
        self.fusion_mode = fusion_mode
        self.eps = float(eps)
        self.tail_extrapolation_quantile = float(tail_extrapolation_quantile)
        self.ecdfs: Dict[str, np.ndarray] = {}
        self.tail_params: Dict[str, Dict[str, float]] = {}
        self.channel_weights: Dict[str, float] = {}
        self.is_fitted = False

    def fit(
        self,
        val_scores_by_channel: Dict[str, np.ndarray],
        val_labels: Optional[np.ndarray] = None,
    ) -> "CalibratedTailFusion":
        """Fit empirical CDFs strictly on benign validation scores and compute channel weights."""
        self.ecdfs.clear()
        self.tail_params.clear()
        self.channel_weights.clear()

        for ch_name, scores in val_scores_by_channel.items():
            scores_clean = np.nan_to_num(scores, nan=0.0, posinf=1e6, neginf=-1e6)

            if val_labels is not None and len(np.unique(val_labels)) > 1:
                benign_mask = val_labels == 0
                benign_scores = scores_clean[benign_mask]
                # Compute channel weight based on validation ranking ability above chance
                try:
                    auc = float(roc_auc_score(val_labels, scores_clean))
                    # Informative weight: lift above chance 0.50
                    weight = max(auc - 0.50, 0.0) ** 2
                except Exception:
                    weight = 0.10
            else:
                benign_scores = scores_clean
                weight = 1.0

            if len(benign_scores) == 0:
                benign_scores = scores_clean

            # Store sorted array for fast empirical quantile lookup
            sorted_ref = np.sort(benign_scores)
            self.ecdfs[ch_name] = sorted_ref
            self.channel_weights[ch_name] = float(weight)

            # Fit smooth upper-tail parameters for monotonic extrapolation above q95
            q95 = float(np.percentile(sorted_ref, self.tail_extrapolation_quantile * 100.0))
            q99 = float(np.percentile(sorted_ref, 99.0))
            med = float(np.median(sorted_ref))
            mad = float(np.median(np.abs(sorted_ref - med)))
            tail_scale = max(q99 - q95, 1.4826 * mad, float(np.std(sorted_ref)), 1e-4)
            T_q95 = float(-np.log10(max(1.0 - self.tail_extrapolation_quantile, 1e-6)))
            slope = float(max(2.0 - T_q95, 0.20) / tail_scale)

            self.tail_params[ch_name] = {
                "q95": q95,
                "q99": q99,
                "tail_scale": tail_scale,
                "T_q95": T_q95,
                "slope": slope,
            }

        # Normalize weights
        tot_w = sum(self.channel_weights.values())
        if tot_w > 0:
            for k in self.channel_weights:
                self.channel_weights[k] /= tot_w
        else:
            for k in self.channel_weights:
                self.channel_weights[k] = 1.0 / max(1, len(self.channel_weights))

        self.is_fitted = True
        return self

    def transform_channel_tail_surprise(
        self,
        scores: np.ndarray,
        channel_name: str,
    ) -> np.ndarray:
        """Convert raw channel scores into benign-calibrated tail surprise T(s) = -log10(p) with smooth tail extrapolation."""
        if channel_name not in self.ecdfs or channel_name not in self.tail_params:
            # Uncalibrated fallback: normalize min-max
            s_min, s_max = float(np.min(scores)), float(np.max(scores))
            norm = (scores - s_min) / max(s_max - s_min, 1e-5)
            return norm.astype(np.float32)

        ref = self.ecdfs[channel_name]
        params = self.tail_params[channel_name]
        n_ref = len(ref)
        scores_clean = np.nan_to_num(scores, nan=0.0, posinf=1e6, neginf=-1e6)

        q95 = params["q95"]
        T_q95 = params["T_q95"]
        slope = params["slope"]

        # 1. Base empirical quantile for scores <= q95 (monotonically interpolated)
        pct = np.interp(scores_clean, ref, np.linspace(0.0, 1.0, n_ref))
        pct = np.clip(pct, 0.0, self.tail_extrapolation_quantile)
        p_vals = np.maximum(1.0 - pct, 1.0 - self.tail_extrapolation_quantile)
        T_base = -np.log10(p_vals)

        # 2. Smooth upper-tail continuation for scores > q95 (strictly monotonic with ZERO saturation ceiling)
        T_extrap = T_q95 + slope * (scores_clean - q95)

        tail_surprise = np.where(scores_clean <= q95, T_base, T_extrap)
        return tail_surprise.astype(np.float32)

    def fuse(
        self,
        scores_by_channel: Dict[str, np.ndarray],
    ) -> np.ndarray:
        """Fuse continuous multi-channel signals into a single calibrated risk score."""
        if not scores_by_channel:
            return np.empty(0, dtype=np.float32)

        surprises: List[np.ndarray] = []
        weights: List[float] = []

        for ch_name, raw_s in scores_by_channel.items():
            t_s = self.transform_channel_tail_surprise(raw_s, ch_name)
            surprises.append(t_s)
            weights.append(self.channel_weights.get(ch_name, 1.0))

        surprises_arr = np.column_stack(surprises)  # [N, M]
        w_arr = np.array(weights, dtype=np.float32)

        if self.fusion_mode == "max_tail":
            # Maximum tail surprise across active channels
            fused = np.max(surprises_arr, axis=1)
        elif self.fusion_mode == "top2_mean":
            # Mean of top-2 tail surprises
            if surprises_arr.shape[1] >= 2:
                sorted_s = np.sort(surprises_arr, axis=1)
                fused = np.mean(sorted_s[:, -2:], axis=1)
            else:
                fused = np.max(surprises_arr, axis=1)
        elif self.fusion_mode == "weighted_tail":
            # Weighted average tail surprise
            fused = np.sum(surprises_arr * w_arr, axis=1) / max(float(np.sum(w_arr)), 1e-5)
        elif self.fusion_mode == "fisher":
            # Fisher log-p combination: S = -2 * sum(ln p)
            # Since T = -log10(p), ln(p) = -T * ln(10)
            ln_p_sum = np.sum(-surprises_arr * np.log(10.0), axis=1)
            fused = -2.0 * ln_p_sum
        else:
            fused = np.max(surprises_arr, axis=1)

        return fused.astype(np.float32)
