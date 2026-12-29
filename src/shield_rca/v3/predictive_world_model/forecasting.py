"""Classical multi-horizon forecasting baselines (B0-B6), exact MASE & 9.9D config math."""

from __future__ import annotations

import hashlib
import time
from typing import Any

import numpy as np
from sklearn.linear_model import Ridge


def compute_forecast_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_persist: np.ndarray,
    *,
    train_naive_mae: float | None = None,
    constant_mask: np.ndarray | None = None,
) -> dict[str, Any]:
    """Exact mathematically separated MASE, Relative MAE, and persistence-relative % improvement."""
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_pred, dtype=np.float64)
    yb = np.asarray(y_persist, dtype=np.float64)

    abs_err = np.abs(yt - yp)
    sq_err = (yt - yp) ** 2
    p_abs = np.abs(yt - yb)
    p_sq = (yt - yb) ** 2

    mae = float(np.mean(abs_err))
    rmse = float(np.sqrt(np.mean(sq_err)))
    med_ae = float(np.median(abs_err))
    p_mae = float(np.mean(p_abs))
    p_rmse = float(np.sqrt(np.mean(p_sq)))

    # Strict distinction: MASE uses TRAINING-derived naive 1-step error denominator!
    mase = round(mae / train_naive_mae, 4) if (train_naive_mae is not None and train_naive_mae > 1e-12) else None
    rel_mae = round(mae / p_mae, 4) if p_mae > 1e-12 else None
    imp_mae_pct = round(100.0 * (p_mae - mae) / p_mae, 2) if p_mae > 1e-12 else None
    imp_rmse_pct = round(100.0 * (p_rmse - rmse) / p_rmse, 2) if p_rmse > 1e-12 else None

    out: dict[str, Any] = {
        "n_targets": int(yt.shape[0]),
        "dim": int(yt.shape[1]) if yt.ndim > 1 else 1,
        "mae": round(mae, 6),
        "rmse": round(rmse, 6),
        "med_ae": round(med_ae, 6),
        "persistence_mae": round(p_mae, 6),
        "persistence_rmse": round(p_rmse, 6),
        "train_naive_mae": round(float(train_naive_mae), 6) if train_naive_mae is not None else None,
        "mase": mase,
        "relative_mae": rel_mae,
        "improvement_vs_persistence_mae_pct": imp_mae_pct,
        "improvement_vs_persistence_rmse_pct": imp_rmse_pct,
    }
    if constant_mask is not None and yt.ndim == 2 and np.any(~constant_mask):
        active = ~constant_mask
        out["active_dims_count"] = int(active.sum())
        out["active_mae"] = round(float(np.mean(abs_err[:, active])), 6)
        out["active_persistence_mae"] = round(float(np.mean(p_abs[:, active])), 6)
    return out


def forecast_baselines_horizon(
    X_train: np.ndarray,
    X_eval: np.ndarray,
    *,
    horizon: int,
    roll_window: int = 8,
    ewma_alpha: float = 0.3,
) -> dict[str, np.ndarray]:
    """Generate strictly causal past-only forecasts for B0-B4 at target offset +horizon."""
    n = len(X_eval)
    if n <= horizon:
        raise ValueError(f"Need > horizon={horizon} eval rows, got {n}.")
    m = n - horizon
    y_true = X_eval[horizon:]
    b0_persist = X_eval[:m]
    train_mean = np.mean(X_train, axis=0, keepdims=True)
    b1_exp_mean = np.repeat(train_mean, m, axis=0).astype(np.float32)

    b2_roll_mean = np.empty_like(y_true)
    b3_roll_med = np.empty_like(y_true)
    b4_ewma = np.empty_like(y_true)

    ewma = X_eval[0].copy()
    for i in range(m):
        st = max(0, i - roll_window + 1)
        win = X_eval[st : i + 1]
        b2_roll_mean[i] = np.mean(win, axis=0)
        b3_roll_med[i] = np.median(win, axis=0)
        if i > 0:
            ewma = ewma_alpha * X_eval[i] + (1.0 - ewma_alpha) * ewma
        b4_ewma[i] = ewma

    return {
        "y_true": y_true,
        "B0_Persistence": b0_persist,
        "B1_ExpandingMean": b1_exp_mean,
        "B2_RollingMean": b2_roll_mean,
        "B3_RollingMedian": b3_roll_med,
        "B4_EWMA": b4_ewma,
    }


def check_seasonal_support(X_train: np.ndarray, *, candidate_period: int = 12) -> dict[str, Any]:
    """Test autocorrelation at candidate_period; returns UNSUPPORTED if absent (no fabrication!)."""
    if len(X_train) < candidate_period * 4:
        return {"supported": False, "status": "UNSUPPORTED_INSUFFICIENT_LENGTH", "period": candidate_period, "mean_autocorr": None}
    # Measure mean absolute lag-P autocorrelation across non-constant columns
    corrs = []
    for j in range(X_train.shape[1]):
        col = X_train[:, j]
        if np.std(col) < 1e-6:
            continue
        a, b = col[:-candidate_period], col[candidate_period:]
        if np.std(a) > 1e-6 and np.std(b) > 1e-6:
            corrs.append(float(np.corrcoef(a, b)[0, 1]))
    mean_ac = float(np.mean(corrs)) if corrs else 0.0
    supported = bool(mean_ac >= 0.45)
    return {
        "supported": supported,
        "status": "SUPPORTED" if supported else "UNSUPPORTED_NO_STRONG_SEASONALITY",
        "period": candidate_period,
        "mean_autocorr": round(mean_ac, 4),
        "threshold": 0.45,
    }


def fit_eval_ridge_forecast(
    X_train: np.ndarray,
    X_val: np.ndarray,
    X_test: np.ndarray,
    *,
    horizon: int,
    residual: bool = True,
    alphas: tuple[float, ...] = (1.0, 10.0, 100.0, 500.0),
) -> dict[str, Any]:
    """Bounded multivariate Ridge direct or residual state-delta forecaster (val-only alpha!)."""
    t0 = time.perf_counter()
    tr_x, tr_y = X_train[:-horizon], (X_train[horizon:] - X_train[:-horizon] if residual else X_train[horizon:])
    va_x, va_y_abs = X_val[:-horizon], X_val[horizon:]
    te_x, te_y_abs = X_test[:-horizon], X_test[horizon:]

    best_alpha = alphas[0]
    best_val_mae = float("inf")
    best_model = None
    for a in alphas:
        reg = Ridge(alpha=a, solver="auto")
        reg.fit(tr_x, tr_y)
        pred_v = (va_x + reg.predict(va_x)) if residual else reg.predict(va_x)
        mae_v = float(np.mean(np.abs(va_y_abs - pred_v)))
        if mae_v < best_val_mae:
            best_val_mae = mae_v
            best_alpha = a
            best_model = reg

    assert best_model is not None
    t_inf = time.perf_counter()
    pred_test = (te_x + best_model.predict(te_x)) if residual else best_model.predict(te_x)
    infer_ms = (time.perf_counter() - t_inf) * 1000.0
    train_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "model": best_model,
        "mode": "residual_delta" if residual else "direct_state",
        "horizon": horizon,
        "selected_alpha": best_alpha,
        "val_mae": round(best_val_mae, 6),
        "train_ms": round(train_ms, 2),
        "infer_ms": round(infer_ms, 2),
        "pred_test": pred_test.astype(np.float32),
        "y_test": te_y_abs.astype(np.float32),
        "persist_test": te_x.astype(np.float32),
    }


def estimate_phase9_9d_neural_configs(input_dim: int = 280, context_len: int = 16, batch_size: int = 16) -> list[dict[str, Any]]:
    """Mathematical resource estimates ONLY (NO neural training executed!)."""
    specs = [
        ("ResidualMLP", 128, 4 * input_dim * 128 + 2 * 128 * input_dim),
        ("GRU", 128, 3 * (input_dim * 128 + 128 * 128) + 128 * input_dim),
        ("GRU_Attention", 128, 3 * (input_dim * 128 + 128 * 128) + 2 * 128 * 128 + 128 * input_dim),
        ("LSTM", 128, 4 * (input_dim * 128 + 128 * 128) + 128 * input_dim),
        ("CausalTCN", 96, 3 * 3 * input_dim * 96 + 3 * 96 * 96 + 96 * input_dim),
        ("CompactTransformer", 96, input_dim * 96 + 2 * (4 * 96 * 96 + 2 * 96 * 192) + 96 * input_dim),
    ]
    out = []
    for name, hdim, params in specs:
        weight_mb = params * 4 / (1024**2)
        adamw_opt_mb = weight_mb * 2.0  # m + v states in FP32
        grad_mb = weight_mb
        act_mb = batch_size * context_len * hdim * 4 * 6 / (1024**2)
        est_total_vram = weight_mb + adamw_opt_mb + grad_mb + act_mb + 256.0  # CUDA context buffer
        out.append({
            "architecture": name,
            "input_dim": input_dim,
            "output_dim": input_dim,
            "hidden_dim": hdim,
            "context_len": context_len,
            "batch_size": batch_size,
            "estimated_params": int(params),
            "estimated_weights_mb": round(weight_mb, 2),
            "estimated_optimizer_mb": round(adamw_opt_mb, 2),
            "estimated_batch_act_mb": round(act_mb, 2),
            "estimated_total_vram_mb": round(est_total_vram, 1),
            "fits_rtx3050_6gb": bool(est_total_vram < 4500.0),
            "is_estimate_not_measured": True,
            "status": "CONFIG_PREPARED_NOT_TRAINED",
        })
    return out
