"""Stage 9.7B — Statistical baselines (B0-B4) and Classical ML candidates (M1-M4)."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.svm import OneClassSVM


def score_b0_persistence(X_test: np.ndarray) -> np.ndarray:
    """B0: L2 distance between consecutive observations (first step = 0)."""
    if len(X_test) == 0:
        return np.array([], dtype=np.float32)
    diffs = np.zeros(len(X_test), dtype=np.float32)
    diffs[1:] = np.linalg.norm(X_test[1:] - X_test[:-1], axis=1)
    return diffs


def score_b1_median_mad(X_train: np.ndarray, X_test: np.ndarray) -> np.ndarray:
    """B1: Multivariate robust median/MAD z-score mean (train-only fit, zero-MAD guarded)."""
    med = np.median(X_train, axis=0)
    mad = np.median(np.abs(X_train - med), axis=0)
    std = np.std(X_train, axis=0)
    scale = np.maximum(np.maximum(1.4826 * mad, 0.5 * std), 1e-3)
    return np.mean(np.abs(X_test - med) / scale, axis=1).astype(np.float32)


def score_b2_ewma(X_test: np.ndarray, alpha: float = 0.3) -> np.ndarray:
    """B2: Causal EWMA residual norm (past-only)."""
    if len(X_test) == 0:
        return np.array([], dtype=np.float32)
    ewma = X_test[0].copy()
    scores = np.zeros(len(X_test), dtype=np.float32)
    for i in range(1, len(X_test)):
        scores[i] = float(np.linalg.norm(X_test[i] - ewma))
        ewma = alpha * X_test[i] + (1.0 - alpha) * ewma
    return scores


def score_b3_percentile(X_train: np.ndarray, X_test: np.ndarray, p: float = 95.0) -> np.ndarray:
    """B3: Train-only p95 exceedance score."""
    ref = np.percentile(np.abs(X_train), p, axis=0)
    ref = np.maximum(ref, 1e-3)
    exc = np.maximum(0.0, np.abs(X_test) - ref) / ref
    return np.mean(exc, axis=1).astype(np.float32)


def score_b4_seasonal(X_train: np.ndarray, X_test: np.ndarray, period: int = 12) -> np.ndarray:
    """B4: Seasonal phase-median residual (train-only phase profile)."""
    if len(X_train) < period:
        return score_b1_median_mad(X_train, X_test)
    profiles = np.array([np.median(X_train[ph::period], axis=0) for ph in range(period)])
    scores = np.zeros(len(X_test), dtype=np.float32)
    for i in range(len(X_test)):
        scores[i] = float(np.linalg.norm(X_test[i] - profiles[i % period]))
    return scores


def fit_score_m1_isolation_forest(X_train: np.ndarray, X_val: np.ndarray, X_test: np.ndarray, *, seed: int = 42, contamination: float = 0.05) -> dict[str, Any]:
    t0 = time.perf_counter()
    clf = IsolationForest(n_estimators=100, contamination=contamination, random_state=seed, n_jobs=1)
    clf.fit(X_train)
    train_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    t1 = time.perf_counter()
    val_scores = (-clf.score_samples(X_val)).astype(np.float32)
    test_scores = (-clf.score_samples(X_test)).astype(np.float32)
    inf_ms = round((time.perf_counter() - t1) * 1000.0, 2)
    return {"model_id": "M1_IsolationForest", "model": clf, "val_scores": val_scores, "test_scores": test_scores, "train_ms": train_ms, "infer_ms": inf_ms}


def fit_score_m2_lof(X_train: np.ndarray, X_val: np.ndarray, X_test: np.ndarray, *, max_train: int = 1500) -> dict[str, Any]:
    t0 = time.perf_counter()
    tr = X_train[:max_train]
    n_nb = min(20, max(2, len(tr) - 1))
    clf = LocalOutlierFactor(n_neighbors=n_nb, novelty=True, n_jobs=1)
    clf.fit(tr)
    train_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    t1 = time.perf_counter()
    val_scores = (-clf.score_samples(X_val)).astype(np.float32)
    test_scores = (-clf.score_samples(X_test)).astype(np.float32)
    inf_ms = round((time.perf_counter() - t1) * 1000.0, 2)
    return {"model_id": "M2_LOF_Novelty", "model": clf, "val_scores": val_scores, "test_scores": test_scores, "train_ms": train_ms, "infer_ms": inf_ms, "bounded_train_n": len(tr)}


def fit_score_m3_ocsvm(X_train: np.ndarray, X_val: np.ndarray, X_test: np.ndarray, *, max_train: int = 1000) -> dict[str, Any]:
    t0 = time.perf_counter()
    tr = X_train[:max_train]
    clf = OneClassSVM(kernel="rbf", gamma="scale", nu=0.05)
    clf.fit(tr)
    train_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    t1 = time.perf_counter()
    val_scores = (-clf.decision_function(X_val)).astype(np.float32)
    test_scores = (-clf.decision_function(X_test)).astype(np.float32)
    inf_ms = round((time.perf_counter() - t1) * 1000.0, 2)
    return {"model_id": "M3_OneClassSVM", "model": clf, "val_scores": val_scores, "test_scores": test_scores, "train_ms": train_ms, "infer_ms": inf_ms, "bounded_train_n": len(tr)}


def fit_score_m4_pca(X_train: np.ndarray, X_val: np.ndarray, X_test: np.ndarray) -> dict[str, Any]:
    t0 = time.perf_counter()
    n_comp = max(1, min(X_train.shape[1] - 1, max(2, X_train.shape[1] // 2)))
    pca = PCA(n_components=n_comp, random_state=42)
    pca.fit(X_train)
    train_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    t1 = time.perf_counter()
    val_rec = pca.inverse_transform(pca.transform(X_val))
    test_rec = pca.inverse_transform(pca.transform(X_test))
    val_err = (X_val - val_rec) ** 2
    test_err = (X_test - test_rec) ** 2
    inf_ms = round((time.perf_counter() - t1) * 1000.0, 2)
    return {
        "model_id": "M4_PCA_Reconstruction",
        "model": pca,
        "n_components": n_comp,
        "explained_variance_ratio": round(float(np.sum(pca.explained_variance_ratio_)), 4),
        "val_scores": np.mean(val_err, axis=1).astype(np.float32),
        "test_scores": np.mean(test_err, axis=1).astype(np.float32),
        "test_feature_errors": test_err.astype(np.float32),
        "train_ms": train_ms,
        "infer_ms": inf_ms,
    }
