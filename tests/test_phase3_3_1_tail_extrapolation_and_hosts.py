"""Unit tests for TRINETRA Phase 3.3.1: Tail-Extrapolated Fusion & Host-Level SOC Aggregation."""

import numpy as np
import pandas as pd
import pytest

from shield_rca.evaluation.host_level_aggregator import HostLevelAggregator
from shield_rca.netflow_surrogate.surrogate_model import NetFlowSurrogateModel
from shield_rca.threat_intel.calibrated_fusion import CalibratedTailFusion


def test_calibrated_tail_fusion_strictly_monotonic_above_max_val() -> None:
    """Invariant: CalibratedTailFusion must be strictly monotonic above max(val) with ZERO plateau."""
    rng = np.random.RandomState(42)
    benign_val = rng.normal(loc=0.0, scale=1.0, size=500).astype(np.float32)
    max_benign = float(np.max(benign_val))

    fusion = CalibratedTailFusion(fusion_mode="max_tail")
    fusion.fit({"test_channel": benign_val})

    # Test extreme scores well above max(val)
    scores_above = np.array(
        [max_benign, max_benign + 1.0, max_benign + 5.0, max_benign + 20.0, max_benign + 100.0, max_benign + 1000.0],
        dtype=np.float32,
    )

    surprises = fusion.transform_channel_tail_surprise(scores_above, "test_channel")
    fused = fusion.fuse({"test_channel": scores_above})

    # 1. Assert strictly increasing differences (zero plateau, zero ties)
    diffs = np.diff(surprises)
    assert np.all(diffs > 0), f"Plateau detected above max(val)! Diffs: {diffs}"

    # 2. Assert fused scores match and are strictly increasing
    fused_diffs = np.diff(fused)
    assert np.all(fused_diffs > 0), f"Fused plateau detected! Diffs: {fused_diffs}"
    assert fused[-1] > fused[0] + 1.0, "Expected significant surprise growth in extreme tail"


def test_host_level_aggregation_strict_host_isolation_and_causality() -> None:
    """Invariant: Host-level aggregation must maintain strict host isolation and causal window boundaries."""
    # 3 hosts across two 300s windows (Window 0: 0-299s, Window 1: 300-599s)
    # Host A (10.0.0.1): pure benign in Window 0 and 1
    # Host B (10.0.0.2): benign in Window 0, botnet in Window 1
    # Host C (10.0.0.3): botnet in Window 0, botnet in Window 1
    times = np.array([10.0, 50.0, 310.0, 350.0, 20.0, 320.0, 30.0, 330.0], dtype=float)
    hosts = np.array([
        "10.0.0.1", "10.0.0.1", "10.0.0.1", "10.0.0.1",
        "10.0.0.2", "10.0.0.2",
        "10.0.0.3", "10.0.0.3"
    ])
    scores = np.array([0.1, 0.2, 0.1, 0.3, 0.1, 0.9, 0.8, 0.85], dtype=float)
    # is_botnet:
    # 10.0.0.1: all 0
    # 10.0.0.2: [0, 1]
    # 10.0.0.3: [1, 1]
    is_bot = np.array([0, 0, 0, 0, 0, 1, 1, 1], dtype=int)

    aggregator = HostLevelAggregator(window_seconds=300.0, aggregation="max")
    host_df = aggregator.aggregate_flows(times, hosts, scores, is_bot)

    # Check Window 0 and 1 for Host A (10.0.0.1)
    a_w0 = host_df[(host_df["src_addr"] == "10.0.0.1") & (host_df["window_idx"] == 0)]
    a_w1 = host_df[(host_df["src_addr"] == "10.0.0.1") & (host_df["window_idx"] == 1)]
    assert len(a_w0) == 1 and a_w0["is_botnet"].iloc[0] == 0
    assert len(a_w1) == 1 and a_w1["is_botnet"].iloc[0] == 0

    # Check Window 0 and 1 for Host B (10.0.0.2)
    b_w0 = host_df[(host_df["src_addr"] == "10.0.0.2") & (host_df["window_idx"] == 0)]
    b_w1 = host_df[(host_df["src_addr"] == "10.0.0.2") & (host_df["window_idx"] == 1)]
    assert len(b_w0) == 1 and b_w0["is_botnet"].iloc[0] == 0, "Host B in Window 0 must be 0!"
    assert len(b_w1) == 1 and b_w1["is_botnet"].iloc[0] == 1, "Host B in Window 1 must be 1!"

    # Check Host C (10.0.0.3)
    c_w0 = host_df[(host_df["src_addr"] == "10.0.0.3") & (host_df["window_idx"] == 0)]
    c_w1 = host_df[(host_df["src_addr"] == "10.0.0.3") & (host_df["window_idx"] == 1)]
    assert len(c_w0) == 1 and c_w0["is_botnet"].iloc[0] == 1
    assert len(c_w1) == 1 and c_w1["is_botnet"].iloc[0] == 1

    # Verify metrics
    metrics = aggregator.evaluate_host_windows(host_df, flow_calibrated_threshold=0.5)
    assert metrics["Unique_Botnet_Hosts"] == 2  # 10.0.0.2 and 10.0.0.3
    assert metrics["Unique_Botnet_Hosts_Detected"] == 2  # Both had max scores >= 0.5 in botnet windows
    assert metrics["Host_Detection_Rate"] == "100.00%"


def test_netflow_hybrid_tail_ensemble_synthesis() -> None:
    """Test NetFlow_Hybrid_TailEnsemble fits sub-models and computes fused scores seamlessly."""
    rng = np.random.RandomState(42)
    n_train = 200
    n_val = 100
    n_feats = 14

    X_tr = rng.randn(n_train, n_feats).astype(np.float32)
    y_tr = (X_tr[:, 0] + X_tr[:, 1] > 0.5).astype(int)

    X_v = rng.randn(n_val, n_feats).astype(np.float32)
    y_v = (X_v[:, 0] + X_v[:, 1] > 0.5).astype(int)

    feat_names = [f"feat_{i}" for i in range(n_feats)]
    ensemble = NetFlowSurrogateModel("NetFlow_Hybrid_TailEnsemble", random_state=42)
    ensemble.fit(X_tr, y_tr, feature_names=feat_names, X_val=X_v, y_val=y_v, target_fpr=0.01)

    assert ensemble.calibrated_threshold > 0.0
    test_scores = ensemble.predict_scores(X_v)
    assert len(test_scores) == n_val
    assert not np.isnan(test_scores).any()
    assert not np.isinf(test_scores).any()
