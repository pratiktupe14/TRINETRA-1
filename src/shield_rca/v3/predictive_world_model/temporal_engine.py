"""Lazy session-isolated temporal indexing, purged splits, leakage audit & train-only scaling."""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np
from sklearn.preprocessing import RobustScaler, StandardScaler


def build_lazy_window_indices(
    sessions: list[dict[str, Any]],
    *,
    context_len: int,
    horizon: int,
    stride: int = 1,
) -> list[tuple[str, int, int]]:
    """Return lazy (session_id, input_end_idx, target_idx) triples without copying arrays!

    Guarantees:
    - Input window [input_end - context_len + 1 .. input_end] stays strictly inside ONE session.
    - Target index (input_end + horizon) stays strictly inside the SAME session.
    """
    if context_len < 1 or horizon < 1:
        raise ValueError("context_len and horizon must be >= 1.")
    triples: list[tuple[str, int, int]] = []
    for s in sessions:
        st, en = int(s["start_row"]), int(s["end_row"])
        sid = str(s["session_id"])
        first_end = st + context_len - 1
        last_end = en - 1 - horizon
        if last_end < first_end:
            continue
        for end_idx in range(first_end, last_end + 1, max(1, stride)):
            triples.append((sid, end_idx, end_idx + horizon))
    return triples


def detect_temporal_leakage(
    train_targets: list[int],
    val_targets: list[int],
    test_targets: list[int],
    *,
    train_input_max: int,
    val_input_min: int,
    val_input_max: int,
    test_input_min: int,
    scaler_fit_partition: str = "train",
    threshold_tuned_on: str = "val",
    cross_session_windows: int = 0,
) -> dict[str, Any]:
    """Automated leakage detector (explicitly fails negative controlled leakage fixtures!)."""
    issues: list[str] = []
    tr_s, va_s, te_s = set(train_targets), set(val_targets), set(test_targets)
    if tr_s & va_s:
        issues.append(f"SHARED_TARGET_TRAIN_VAL ({len(tr_s & va_s)})")
    if tr_s & te_s:
        issues.append(f"SHARED_TARGET_TRAIN_TEST ({len(tr_s & te_s)})")
    if va_s & te_s:
        issues.append(f"SHARED_TARGET_VAL_TEST ({len(va_s & te_s)})")
    if train_targets and val_input_min <= max(train_targets):
        issues.append("TEMPORAL_OVERLAP_TRAIN_TARGET_VAL_INPUT")
    if val_targets and test_input_min <= max(val_targets):
        issues.append("TEMPORAL_OVERLAP_VAL_TARGET_TEST_INPUT")
    if scaler_fit_partition != "train":
        issues.append(f"SCALER_LEAKAGE ({scaler_fit_partition})")
    if threshold_tuned_on == "test":
        issues.append("TEST_THRESHOLD_LEAKAGE")
    if cross_session_windows > 0:
        issues.append(f"CROSS_SESSION_CONTAMINATION ({cross_session_windows})")
    return {
        "leakage_clean": len(issues) == 0,
        "issues": issues,
        "train_target_count": len(train_targets),
        "val_target_count": len(val_targets),
        "test_target_count": len(test_targets),
    }


def fit_train_only_scaler(
    X_train: np.ndarray,
    *,
    method: str = "robust",
    clip_abs: float = 10.0,
) -> tuple[Any, dict[str, Any]]:
    """Fit scaler exclusively on training partition; returns frozen scaler + metadata."""
    clean = np.nan_to_num(X_train, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    scaler = RobustScaler() if method == "robust" else StandardScaler()
    scaler.fit(clean)
    meta = {
        "method": method,
        "fit_rows": int(clean.shape[0]),
        "dim": int(clean.shape[1]),
        "clip_abs": clip_abs,
        "fit_partition": "train_only",
        "stats_hash": hashlib.sha256(clean[:64].tobytes()).hexdigest()[:16],
    }
    return scaler, meta


def apply_frozen_scaler(scaler: Any, X: np.ndarray, *, clip_abs: float = 10.0) -> np.ndarray:
    clean = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    return np.clip(scaler.transform(clean), -clip_abs, clip_abs).astype(np.float32)
