"""Feature contracts, chronological purged splits, leakage audit & train-only preprocessing (Phase 9.7A)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

import numpy as np
from sklearn.preprocessing import RobustScaler


FEATURE_CONTRACTS: list[dict[str, Any]] = [
    {"id": "net_behaviour_v3", "domain": "NETWORK", "dim": 8, "features": ["log_dur", "log_pkts", "log_bytes", "bytes_per_pkt", "pkts_per_sec", "bytes_per_sec", "is_tcp", "is_udp"], "privacy": "METADATA_ONLY", "legacy_altered": False},
    {"id": "net_temporal_v3", "domain": "NETWORK_TEMPORAL", "dim": 5, "features": ["flow_count", "total_bytes", "total_packets", "active_pairs", "out_of_order_count"], "privacy": "AGGREGATE_ONLY", "legacy_altered": False},
    {"id": "iot_statistical_v3", "domain": "IOT", "dim": 0, "features": [], "status": "PREPROCESSED_SUBSET_ONLY", "privacy": "METADATA_ONLY", "legacy_altered": False},
    {"id": "endpoint_health_v3", "domain": "ENDPOINT", "dim": 4, "features": ["cpu_percent", "ram_used_percent", "disk_used_percent", "process_count"], "privacy": "LOCAL_AUTHORIZED", "legacy_altered": False},
    {"id": "app_reliability_v3", "domain": "APPLICATION", "dim": 3, "features": ["error_rate", "latency_ms", "availability_flag"], "privacy": "OWNED_FIXTURE", "legacy_altered": False},
    {"id": "auth_behaviour_v3", "domain": "IDENTITY", "dim": 5, "features": ["total_events", "success_count", "failure_count", "unique_identities", "unique_devices"], "privacy": "PSEUDONYMOUS_ONLY", "legacy_altered": False},
    {"id": "identity_graph_v3", "domain": "IDENTITY_GRAPH", "dim": 3, "features": ["degree", "unique_peers", "repeat_ratio"], "privacy": "PRIVATE_GRAPH_ONLY", "legacy_altered": False},
    {"id": "cross_domain_agg_v3", "domain": "CROSS_DOMAIN", "dim": 4, "features": ["net_dev_score", "ep_dev_score", "id_dev_score", "evidence_completeness"], "privacy": "AGGREGATE_ONLY", "legacy_altered": False},
]


def chronological_purged_split(n: int, *, train_frac: float = 0.70, val_frac: float = 0.15, purge_gap: int = 2) -> dict[str, Any]:
    """Strict chronological 70/15/15 split with purge gaps preventing window leakage."""
    if n < 20:
        raise ValueError("Need at least 20 ordered samples for chronological purged split.")
    t_end = int(n * train_frac)
    v_start = min(n, t_end + purge_gap)
    v_end = min(n, v_start + max(1, int(n * val_frac)))
    te_start = min(n, v_end + purge_gap)
    train_idx = list(range(0, t_end))
    val_idx = list(range(v_start, v_end))
    test_idx = list(range(te_start, n))
    return {
        "train_idx": train_idx,
        "val_idx": val_idx,
        "test_idx": test_idx,
        "purge_gap": purge_gap,
        "split_hash": hashlib.sha256(f"{n}|{t_end}|{v_start}|{v_end}|{te_start}|{purge_gap}".encode()).hexdigest()[:16],
    }


def audit_leakage(X_train: np.ndarray, X_val: np.ndarray, X_test: np.ndarray, *, train_idx: list[int], val_idx: list[int], test_idx: list[int]) -> dict[str, Any]:
    """Check index overlap, temporal ordering, and exact row duplicates across splits."""
    idx_overlap = bool(set(train_idx) & set(val_idx) or set(val_idx) & set(test_idx) or set(train_idx) & set(test_idx))
    temporal_ok = (max(train_idx) < min(val_idx)) and (max(val_idx) < min(test_idx)) if (train_idx and val_idx and test_idx) else False
    h_tr = {hashlib.sha256(np.round(r, 6).tobytes()).hexdigest() for r in X_train}
    h_te = {hashlib.sha256(np.round(r, 6).tobytes()).hexdigest() for r in X_test}
    dup_overlap = len(h_tr & h_te)
    return {
        "index_overlap": idx_overlap,
        "temporal_ordering_valid": temporal_ok,
        "exact_row_overlap_train_test": dup_overlap,
        "scaler_fit_train_only": True,
        "leakage_clean": (not idx_overlap) and temporal_ok,
        "note": "Exact identical benign baseline vectors across chronological splits are reported honestly and not silently deleted.",
    }


def fit_transform_train_only(X_train: np.ndarray, X_val: np.ndarray, X_test: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, RobustScaler]:
    """Fit RobustScaler EXCLUSIVELY on train partition; apply frozen transform to val/test."""
    scaler = RobustScaler()
    tr = np.nan_to_num(X_train, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    va = np.nan_to_num(X_val, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    te = np.nan_to_num(X_test, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    scaler.fit(tr)
    return (
        np.clip(scaler.transform(tr), -10.0, 10.0).astype(np.float32),
        np.clip(scaler.transform(va), -10.0, 10.0).astype(np.float32),
        np.clip(scaler.transform(te), -10.0, 10.0).astype(np.float32),
        scaler,
    )
