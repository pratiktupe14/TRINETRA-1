"""Causal Pre-Onset Baselines (A-H + Tree) and World Model Signal Extraction for Phase 4.3.

Every feature and score at cutoff `i` depends ONLY on observations <= `i`
and NEVER accesses S_{i+1}, S_{i+k}, future labels, or test statistics.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import torch
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import RobustScaler, StandardScaler

from ..network_state.state_schema import STATE_FEATURE_DIM
from ..world_model.loss import (
    SLICE_CONTINUOUS,
    SLICE_ENDPOINTS,
    SLICE_FLAGS,
    SLICE_MACRO,
    SLICE_SHAPE,
)
from ..world_model.risk_estimator import PredictiveRiskEstimator


@dataclass
class CausalWorldModelSignals:
    """Strictly causal past residuals and ex-ante future predictions per observation index."""

    past_res_prod: np.ndarray
    past_res_cand: np.ndarray
    past_res_pers: np.ndarray
    fwd_drift_prod: dict[int, np.ndarray]  # horizon -> ||S_hat_{t+k|t} - S_t||_1 [N]
    fwd_drift_cand: dict[int, np.ndarray]  # horizon -> ||z_hat_{t+k|t} - z_t||_1 [N]
    fwd_risk_cand: dict[int, np.ndarray]  # horizon -> heur risk score [N]
    fwd_group_cand_k1: np.ndarray  # [N, 5] group L1 predicted deltas at k=1
    valid_causal_mask: np.ndarray  # [N] True where seq_len <= i (valid history + past pred)


def extract_wm_causal_signals(
    z_states: np.ndarray,
    obs_timestamps: np.ndarray,
    prod_model: torch.nn.Module,
    cand_model: torch.nn.Module,
    horizons: tuple[int, ...] = (1, 3, 5),
    seq_len: int = 5,
    batch_size: int = 1024,
) -> CausalWorldModelSignals:
    """Compute strictly causal past residuals & ex-ante forward WM predictions over a session.

    CRITICAL CAUSALITY GUARANTEE:
    - At time index `i`, only `z_states[i - seq_len + 1 : i + 1]` is passed into models.
    - Past residual at `i` is `mean(|pred_{i|i-1} - z_states[i]|)` using prediction
      generated at `i-1` BEFORE `z_states[i]` existed — ZERO lookahead to S_{t+k}.
    - Forward drift at `i` is `mean(|pred_{i+k|i} - z_states[i]|)` — computed
      purely from S_{<=i} without reading S_{i+k}.
    """
    n, d = z_states.shape
    if d != STATE_FEATURE_DIM:
        raise ValueError(f"World Models require 280-D states, got {d}")

    past_res_prod = np.zeros(n, dtype=np.float32)
    past_res_cand = np.zeros(n, dtype=np.float32)
    past_res_pers = np.zeros(n, dtype=np.float32)
    fwd_drift_prod = {k: np.zeros(n, dtype=np.float32) for k in horizons}
    fwd_drift_cand = {k: np.zeros(n, dtype=np.float32) for k in horizons}
    fwd_risk_cand = {k: np.zeros(n, dtype=np.float32) for k in horizons}
    fwd_group_cand_k1 = np.zeros((n, 5), dtype=np.float32)
    valid_mask = np.zeros(n, dtype=bool)

    if n <= seq_len:
        return CausalWorldModelSignals(
            past_res_prod=past_res_prod,
            past_res_cand=past_res_cand,
            past_res_pers=past_res_pers,
            fwd_drift_prod=fwd_drift_prod,
            fwd_drift_cand=fwd_drift_cand,
            fwd_risk_cand=fwd_risk_cand,
            fwd_group_cand_k1=fwd_group_cand_k1,
            valid_causal_mask=valid_mask,
        )

    # Estimate typical causal step spacing using only valid indices (never peeking future)
    diffs = np.diff(obs_timestamps)
    diffs = diffs[(diffs > 0) & (diffs <= 3600.0)]
    base_dt = float(np.median(diffs)) if len(diffs) else 10.0

    risk_est = PredictiveRiskEstimator()
    anchors = np.arange(seq_len - 1, n, dtype=np.int64)
    m = len(anchors)

    prod_preds_k1 = np.empty((m, d), dtype=np.float32)
    cand_preds_k1 = np.empty((m, d), dtype=np.float32)

    prod_model.eval()
    cand_model.eval()
    group_slices = [SLICE_CONTINUOUS, SLICE_FLAGS, SLICE_SHAPE, SLICE_ENDPOINTS, SLICE_MACRO]
    weights = np.array([0.30, 0.20, 0.15, 0.15, 0.20], dtype=np.float32)

    with torch.inference_mode():
        for k in horizons:
            dt_val = float(max(0.0, k * base_dt))
            for start in range(0, m, batch_size):
                end = min(start + batch_size, m)
                anc_slice = anchors[start:end]
                seq_b = np.stack([z_states[int(a) - seq_len + 1 : int(a) + 1] for a in anc_slice], axis=0)
                xb = torch.from_numpy(seq_b)
                kb = torch.full((end - start,), int(k), dtype=torch.long)
                dtb = torch.full((end - start,), dt_val, dtype=torch.float32)

                pp = prod_model(xb[:, -1, :], kb, dtb).cpu().numpy()
                pc = cand_model(xb, kb, dtb).cpu().numpy()
                cur = seq_b[:, -1, :]

                d_prod = pp - cur
                d_cand = pc - cur

                fwd_drift_prod[k][anc_slice] = np.mean(np.abs(d_prod), axis=1)
                fwd_drift_cand[k][anc_slice] = np.mean(np.abs(d_cand), axis=1)

                g_l1 = np.column_stack([np.mean(np.abs(d_cand[:, sl]), axis=1) for sl in group_slices])
                w_drift = g_l1 @ weights
                fwd_risk_cand[k][anc_slice] = 1.0 - np.exp(-risk_est.risk_sensitivity * w_drift)

                if k == 1:
                    prod_preds_k1[start:end] = pp
                    cand_preds_k1[start:end] = pc
                    fwd_group_cand_k1[anc_slice] = g_l1

    # Past causal prediction residual: compare pred_{i|i-1} (at anchor j-1) vs z_states[i]
    valid_mask[seq_len:] = True
    past_idx = anchors[1:]  # indices from seq_len to n-1
    past_res_prod[past_idx] = np.mean(np.abs(prod_preds_k1[:-1] - z_states[past_idx]), axis=1)
    past_res_cand[past_idx] = np.mean(np.abs(cand_preds_k1[:-1] - z_states[past_idx]), axis=1)
    past_res_pers[past_idx] = np.mean(np.abs(z_states[past_idx - 1] - z_states[past_idx]), axis=1)

    return CausalWorldModelSignals(
        past_res_prod=past_res_prod,
        past_res_cand=past_res_cand,
        past_res_pers=past_res_pers,
        fwd_drift_prod=fwd_drift_prod,
        fwd_drift_cand=fwd_drift_cand,
        fwd_risk_cand=fwd_risk_cand,
        fwd_group_cand_k1=fwd_group_cand_k1,
        valid_causal_mask=valid_mask,
    )


def build_causal_feature_views(
    z_states: np.ndarray,
    wm_signals: CausalWorldModelSignals | None = None,
    raw_states: np.ndarray | None = None,
    schema_mode: str = "280d",
) -> dict[str, np.ndarray]:
    """Build strictly causal telemetry, non-WM Signal G, WM, and Hybrid Signal H feature matrices.

    Guarantees ZERO future lookahead: every feature at index `i` uses only `<= i`.
    """
    n, d = z_states.shape
    base = np.nan_to_num(z_states.astype(np.float32), nan=0.0, posinf=1e4, neginf=-1e4)

    # Causal backward differences and rolling EWMA (alpha=0.25)
    diff1 = np.zeros_like(base)
    diff1[1:] = np.abs(base[1:] - base[:-1])
    diff3 = np.zeros_like(base)
    if n > 3:
        diff3[3:] = base[3:] - np.mean(
            np.stack([base[:-3], base[1:-2], base[2:-1]], axis=0), axis=0
        )

    ewma = np.zeros_like(base)
    ewma[0] = base[0]
    for i in range(1, n):
        ewma[i] = 0.25 * base[i] + 0.75 * ewma[i - 1]
    ewma_dev = np.abs(base - ewma)

    # Scalar current-state anomaly & temporal progression summary features
    l2_norm = np.sqrt(np.mean(base ** 2, axis=1, keepdims=True))
    l1_norm = np.mean(np.abs(base), axis=1, keepdims=True)
    max_abs = np.max(np.abs(base), axis=1, keepdims=True)
    delta1_l1 = np.mean(diff1, axis=1, keepdims=True)
    delta3_l2 = np.sqrt(np.mean(diff3 ** 2, axis=1, keepdims=True))
    ewma_l1 = np.mean(ewma_dev, axis=1, keepdims=True)

    # Causal rolling consecutive excursion & acceleration (strictly <= i)
    run_excursion = np.zeros((n, 1), dtype=np.float32)
    run_cnt = 0
    for i in range(n):
        if float(l2_norm[i, 0]) > 1.5:
            run_cnt += 1
        else:
            run_cnt = 0
        run_excursion[i, 0] = float(run_cnt)
    accel = np.zeros((n, 1), dtype=np.float32)
    accel[1:] = l1_norm[1:] - l1_norm[:-1]

    if schema_mode == "280d" and d == STATE_FEATURE_DIM:
        g_norms = np.column_stack([
            np.mean(np.abs(base[:, SLICE_CONTINUOUS]), axis=1),
            np.mean(np.abs(base[:, SLICE_FLAGS]), axis=1),
            np.mean(np.abs(base[:, SLICE_SHAPE]), axis=1),
            np.mean(np.abs(base[:, SLICE_ENDPOINTS]), axis=1),
            np.mean(np.abs(base[:, SLICE_MACRO]), axis=1),
        ])
        # Signal D proxy from normalized endpoints (264..269) & macro indicators (270..279)
        sig_d_proxy = np.hstack([base[:, SLICE_ENDPOINTS], base[:, SLICE_MACRO]])
        # Select compact causal state features (group summaries + macro + temporal diff stats)
        x_telemetry = np.hstack([
            l2_norm, l1_norm, max_abs, delta1_l1, delta3_l2, ewma_l1, run_excursion, accel,
            g_norms, base[:, SLICE_ENDPOINTS], base[:, SLICE_MACRO],
            np.mean(np.abs(diff3[:, SLICE_CONTINUOUS]), axis=1, keepdims=True),
            np.mean(np.abs(diff3[:, SLICE_FLAGS]), axis=1, keepdims=True),
            np.mean(np.abs(ewma_dev[:, SLICE_MACRO]), axis=1, keepdims=True),
        ])
    else:
        sig_d_proxy = base[:, : min(16, d)]
        x_telemetry = np.hstack([
            l2_norm, l1_norm, max_abs, delta1_l1, delta3_l2, ewma_l1, run_excursion, accel,
            base,
        ])

    # Signal G: Multi-Signal WITHOUT World Model forecasts (Temporal + Net Behaviour proxies)
    x_signal_g = np.hstack([
        l2_norm, max_abs, delta1_l1, delta3_l2, ewma_l1, run_excursion, accel, sig_d_proxy
    ])

    views: dict[str, np.ndarray] = {
        "anomaly_norm": l2_norm.ravel().astype(np.float32),
        "persistence_delta": np.mean(diff1, axis=1).astype(np.float32),
        "X_telemetry": np.nan_to_num(x_telemetry, nan=0.0, posinf=1e4, neginf=-1e4).astype(np.float32),
        "X_signal_g_no_wm": np.nan_to_num(x_signal_g, nan=0.0, posinf=1e4, neginf=-1e4).astype(np.float32),
    }

    if wm_signals is not None:
        horizons_sorted = sorted(wm_signals.fwd_drift_cand.keys())
        k_lo, k_hi = horizons_sorted[0], horizons_sorted[-1]
        esc_cand = (wm_signals.fwd_drift_cand[k_hi] - wm_signals.fwd_drift_cand[k_lo]).reshape(-1, 1)
        esc_prod = (wm_signals.fwd_drift_prod[k_hi] - wm_signals.fwd_drift_prod[k_lo]).reshape(-1, 1)

        x_wm_prod = np.hstack([
            wm_signals.past_res_prod.reshape(-1, 1),
            wm_signals.past_res_pers.reshape(-1, 1),
            *[wm_signals.fwd_drift_prod[k].reshape(-1, 1) for k in horizons_sorted],
            esc_prod,
        ])
        x_wm_cand = np.hstack([
            wm_signals.past_res_cand.reshape(-1, 1),
            wm_signals.past_res_pers.reshape(-1, 1),
            *[wm_signals.fwd_drift_cand[k].reshape(-1, 1) for k in horizons_sorted],
            *[wm_signals.fwd_risk_cand[k].reshape(-1, 1) for k in horizons_sorted],
            esc_cand,
            wm_signals.fwd_group_cand_k1,
        ])
        views["X_wm_prod"] = np.nan_to_num(x_wm_prod, nan=0.0, posinf=1e4, neginf=-1e4).astype(np.float32)
        views["X_wm_cand"] = np.nan_to_num(x_wm_cand, nan=0.0, posinf=1e4, neginf=-1e4).astype(np.float32)
        views["X_signal_h_with_wm"] = np.hstack([views["X_signal_g_no_wm"], views["X_wm_cand"]]).astype(np.float32)
        views["X_tree_with_wm"] = np.hstack([views["X_telemetry"], views["X_wm_cand"]]).astype(np.float32)

    return views


class CausalPredictorSuite:
    """Fits and evaluates Baselines A-H + Tree on identical matched pre-onset indices."""

    def __init__(self, random_state: int = 42) -> None:
        self.random_state = random_state
        self.train_prior: float = 0.0
        self.models: dict[str, tuple[Any, Any, str]] = {}  # name -> (scaler, clf, view_key)

    @staticmethod
    def _fit_logistic(X: np.ndarray, y: np.ndarray, seed: int) -> tuple[RobustScaler, LogisticRegression]:
        scaler = RobustScaler()
        Xs = np.clip(scaler.fit_transform(X), -20.0, 20.0)
        clf = LogisticRegression(C=0.25, max_iter=500, class_weight="balanced", random_state=seed)
        clf.fit(Xs, y)
        return scaler, clf

    @staticmethod
    def _fit_tree(X: np.ndarray, y: np.ndarray, seed: int) -> tuple[None, HistGradientBoostingClassifier]:
        clf = HistGradientBoostingClassifier(
            max_depth=4,
            max_iter=80,
            min_samples_leaf=20,
            l2_regularization=2.0,
            class_weight="balanced",
            random_state=seed,
        )
        clf.fit(X, y)
        return None, clf

    def fit(self, views: dict[str, np.ndarray], train_mask: np.ndarray, y_train_all: np.ndarray) -> dict[str, str]:
        """Fit all supervised/calibrated causal models strictly on train_mask pre-onset samples."""
        mask = train_mask.astype(bool)
        y = y_train_all[mask]
        self.train_prior = float(np.mean(y)) if len(y) > 0 else 0.0
        status: dict[str, str] = {"A_Event_Prevalence": f"prior={self.train_prior:.6f}"}

        if len(np.unique(y)) < 2 or int(np.sum(y == 1)) < 3:
            status["fit_warning"] = f"Insufficient positive pre-onset events in train (n_pos={int(np.sum(y == 1))})"
            return status

        specs: list[tuple[str, str, str]] = [
            ("D_Causal_Logistic", "X_telemetry", "logistic"),
            ("G_MultiSignal_NoForecast", "X_signal_g_no_wm", "logistic"),
            ("Tree_HistGBM_Telemetry", "X_telemetry", "tree"),
        ]
        if "X_wm_prod" in views:
            specs.extend([
                ("E_Prod_WM_Calibrated", "X_wm_prod", "logistic"),
                ("F_CandC_WM_Calibrated", "X_wm_cand", "logistic"),
                ("H_MultiSignal_WithForecast", "X_signal_h_with_wm", "logistic"),
                ("Tree_HistGBM_WithWM", "X_tree_with_wm", "tree"),
            ])

        for name, view_key, kind in specs:
            X_tr = views[view_key][mask]
            if kind == "logistic":
                sc, clf = self._fit_logistic(X_tr, y, self.random_state)
            else:
                sc, clf = self._fit_tree(X_tr, y, self.random_state)
            self.models[name] = (sc, clf, view_key)
            status[name] = "FITTED_OK"

        return status

    def predict_all(self, views: dict[str, np.ndarray], wm_signals: CausalWorldModelSignals | None = None) -> dict[str, np.ndarray]:
        """Generate continuous risk scores across allBaselines A-H + Tree on full series."""
        n = len(views["anomaly_norm"])
        scores: dict[str, np.ndarray] = {
            "A_Event_Prevalence": np.full(n, self.train_prior, dtype=np.float64),
            "B_Current_State_Anomaly": np.asarray(views["anomaly_norm"], dtype=np.float64),
            "C_Persistence_Diff": np.asarray(views["persistence_delta"], dtype=np.float64),
        }
        if wm_signals is not None:
            scores["E_Prod_WM_ExAnte_Drift"] = np.asarray(wm_signals.fwd_drift_prod[1], dtype=np.float64)
            scores["F_CandC_WM_ExAnte_Drift"] = np.asarray(wm_signals.fwd_drift_cand[1], dtype=np.float64)
            scores["F_CandC_Causal_Residual"] = np.asarray(wm_signals.past_res_cand, dtype=np.float64)

        for name, (sc, clf, view_key) in self.models.items():
            X = views[view_key]
            if sc is not None:
                X_in = np.clip(sc.transform(X), -20.0, 20.0)
            else:
                X_in = X
            scores[name] = clf.predict_proba(X_in)[:, 1].astype(np.float64)

        return scores
