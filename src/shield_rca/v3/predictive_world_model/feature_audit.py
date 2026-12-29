"""Exact 280-D Network State field-level contract mapping & bounded quality audit."""

from __future__ import annotations

from typing import Any

import numpy as np

from shield_rca.network_state.state_schema import (
    GROUP_CONTINUOUS,
    GROUP_ENDPOINT_DERIVED,
    GROUP_MACRO_INDICATORS,
    GROUP_SHAPE,
    GROUP_TCP_FLAGS,
    STATE_FEATURE_NAMES,
)


def build_280d_contract_rows() -> list[dict[str, Any]]:
    """Build deterministic field-level contract across all 280 actual state dimensions."""
    rows: list[dict[str, Any]] = []
    idx = 0
    for feat in GROUP_CONTINUOUS:
        for stat in ("mean", "std", "max", "last", "trend"):
            rows.append({
                "index": idx, "name": STATE_FEATURE_NAMES[idx], "group": "CONTINUOUS_TRAFFIC",
                "source_feature": feat, "stat": stat, "formula": f"{stat}({feat}[t-T+1:t])",
                "dtype": "float32", "availability": "WINDOW_END", "classification": "DERIVED_VALID",
                "inference_available": True, "leakage_risk": "LOW_CAUSAL_PAST_ONLY",
            })
            idx += 1
    for feat in GROUP_TCP_FLAGS:
        for stat in ("mean", "max", "last", "delta"):
            rows.append({
                "index": idx, "name": STATE_FEATURE_NAMES[idx], "group": "TCP_FLAGS",
                "source_feature": feat, "stat": stat, "formula": f"{stat}({feat}[t-T+1:t])",
                "dtype": "float32", "availability": "WINDOW_END", "classification": "DERIVED_VALID",
                "inference_available": True, "leakage_risk": "LOW_CAUSAL_PAST_ONLY",
            })
            idx += 1
    for feat in GROUP_SHAPE:
        for stat in ("mean", "last"):
            rows.append({
                "index": idx, "name": STATE_FEATURE_NAMES[idx], "group": "SHAPE_DISTRIBUTION",
                "source_feature": feat, "stat": stat, "formula": f"{stat}({feat}[t-T+1:t])",
                "dtype": "float32", "availability": "WINDOW_END", "classification": "DERIVED_VALID",
                "inference_available": True, "leakage_risk": "LOW_CAUSAL_PAST_ONLY",
            })
            idx += 1
    for feat in GROUP_ENDPOINT_DERIVED:
        rows.append({
            "index": idx, "name": STATE_FEATURE_NAMES[idx], "group": "ENDPOINT_DERIVED",
            "source_feature": "dst_port/src_port/protocol", "stat": "aggregate", "formula": feat,
            "dtype": "float32", "availability": "WINDOW_END", "classification": "DERIVED_VALID",
            "inference_available": True, "leakage_risk": "LOW_CAUSAL_PAST_ONLY",
        })
        idx += 1
    for feat in GROUP_MACRO_INDICATORS:
        rows.append({
            "index": idx, "name": STATE_FEATURE_NAMES[idx], "group": "MACRO_INDICATORS",
            "source_feature": "cross_flow_window", "stat": "aggregate", "formula": feat,
            "dtype": "float32", "availability": "WINDOW_END", "classification": "DERIVED_VALID",
            "inference_available": True, "leakage_risk": "LOW_CAUSAL_PAST_ONLY",
        })
        idx += 1
    assert idx == 280
    return rows


def audit_feature_matrix(X: np.ndarray, masks: np.ndarray | None = None, *, feature_names: list[str] | None = None) -> dict[str, Any]:
    """Audit variance, missingness, constant/zero-filled columns & non-finite values."""
    arr = np.asarray(X, dtype=np.float32)
    n, d = arr.shape
    non_finite_mask = ~np.isfinite(arr)
    clean = np.where(non_finite_mask, 0.0, arr)
    stds = np.std(clean, axis=0)
    means = np.mean(clean, axis=0)
    zero_fracs = np.mean(clean == 0.0, axis=0)

    const_idx = [int(i) for i in np.where(stds < 1e-8)[0]]
    all_zero_idx = [int(i) for i in np.where(zero_fracs > 0.9999)[0]]
    high_var_idx = [int(i) for i in np.argsort(-stds)[:10]]

    obs_frac = float(np.mean(masks)) if masks is not None else 1.0
    always_missing_idx = [int(i) for i in np.where(np.mean(masks, axis=0) < 0.01)[0]] if masks is not None else []
    usable_dims = d - len(set(const_idx) | set(always_missing_idx))
    names = feature_names or [f"f{i:03d}" for i in range(d)]

    return {
        "n_rows_sampled": int(n),
        "total_dims": int(d),
        "usable_non_constant_dims": int(usable_dims),
        "constant_dims_count": len(const_idx),
        "all_zero_dims_count": len(all_zero_idx),
        "always_missing_dims_count": len(always_missing_idx),
        "non_finite_count": int(non_finite_mask.sum()),
        "observed_mask_fraction": round(obs_frac, 4),
        "constant_dim_names": [names[i] for i in const_idx[:25]],
        "top_variance_dims": [{"dim": names[i], "std": round(float(stds[i]), 4), "mean": round(float(means[i]), 4)} for i in high_var_idx],
    }
