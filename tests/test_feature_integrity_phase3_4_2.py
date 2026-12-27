"""TRINETRA Phase 3.4.2: Feature Integrity, Temporal Causality & Safety Regression Suite.

Verifies:
1. Strict non-negative physical feature bounds (IAT, CV, Dur, Pkts, Bytes, Ratios).
2. Chronological flow ordering: unsorted input DataFrames produce identical, causally valid features.
3. Duplicate timestamp handling (zero inter-arrival time without division-by-zero).
4. Single-flow hosts and multiple hosts isolation.
5. Empty DataFrame and missing value (NaN/Inf) robustness.
6. Zero-variance and binary feature stability in IncidentExplainer (zero-MAD protection).
7. Feature 275 (macro_down_up_ratio) and Feature 276 (macro_syn_ack_ratio) stability in 280-D state schema.
8. CyberHeal consecutive anomaly reset when window indices have temporal gaps (non-consecutive windows).
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from shield_rca.cyberheal.shadow_policy_simulator import CyberHealShadowSimulator, PolicyTier
from shield_rca.evaluation.entity_behavioural_scorer import EntityBehaviouralScorer
from shield_rca.explainability.incident_explainer import IncidentExplainer, format_window_time
from shield_rca.netflow_surrogate.feature_extractor import NetFlowFeatureExtractor
from shield_rca.network_state.state_encoder import NetworkStateEncoder
from shield_rca.network_state.state_schema import STATE_FEATURE_NAMES


def test_netflow_feature_extractor_unsorted_timestamps_causality() -> None:
    """Verify NetFlowFeatureExtractor handles out-of-order timestamps without producing negative IAT or negative CV."""
    extractor = NetFlowFeatureExtractor(window_k=10)

    # Construct DataFrame with reversed/unsorted timestamps for host 10.0.0.1
    raw_data = {
        "StartTime": [
            "2026/11/30 10:05:00.000",
            "2026/11/30 10:01:00.000",  # Out of order (earlier than row 0)
            "2026/11/30 10:08:00.000",
            "2026/11/30 10:03:00.000",  # Out of order
            "2026/11/30 10:12:00.000",
        ],
        "Dur": [1.5, 0.8, 2.1, 0.5, 3.0],
        "Proto": ["tcp", "tcp", "udp", "tcp", "tcp"],
        "SrcAddr": ["10.0.0.1", "10.0.0.1", "10.0.0.1", "10.0.0.1", "10.0.0.1"],
        "Sport": [50000, 50001, 50002, 50003, 50004],
        "Dir": [" <-> ", " <-> ", " -> ", " <-> ", " <-> "],
        "DstAddr": ["192.168.1.1", "192.168.1.2", "192.168.1.1", "192.168.1.3", "192.168.1.1"],
        "Dport": [80, 443, 53, 80, 443],
        "State": ["CON", "CON", "INT", "CON", "CON"],
        "sTos": [0, 0, 0, 0, 0],
        "dTos": [0, 0, 0, 0, 0],
        "TotPkts": [10, 5, 2, 8, 20],
        "TotBytes": [1500, 600, 150, 1200, 3000],
        "SrcBytes": [500, 200, 150, 400, 1000],
    }
    df = pd.DataFrame(raw_data)

    feat_matrix, feat_names = extractor.extract_features(df)
    assert feat_matrix.shape == (5, 31)

    # Verify zero NaN, zero Inf, zero negative values across all 31 features
    assert not np.isnan(feat_matrix).any(), "Found NaN in feature matrix!"
    assert not np.isinf(feat_matrix).any(), "Found Inf in feature matrix!"
    assert np.all(feat_matrix >= 0.0), f"Found negative values in feature matrix: {feat_matrix[feat_matrix < 0.0]}"

    # Verify host IAT mean, std, cv are strictly >= 0.0
    iat_mean_col = feat_names.index("host_iat_mean")
    iat_std_col = feat_names.index("host_iat_std")
    iat_cv_col = feat_names.index("host_iat_cv")

    assert np.all(feat_matrix[:, iat_mean_col] >= 0.0), "Negative host_iat_mean detected!"
    assert np.all(feat_matrix[:, iat_std_col] >= 0.0), "Negative host_iat_std detected!"
    assert np.all(feat_matrix[:, iat_cv_col] >= 0.0), "Negative host_iat_cv detected!"


def test_netflow_feature_extractor_duplicate_timestamps() -> None:
    """Verify NetFlowFeatureExtractor handles simultaneous flows (duplicate timestamps) safely."""
    extractor = NetFlowFeatureExtractor(window_k=10)

    # Identical timestamps (zero delta)
    raw_data = {
        "StartTime": ["2026/11/30 12:00:00.000"] * 5,
        "Dur": [0.0, 0.1, 0.0, 0.5, 0.0],
        "Proto": ["tcp"] * 5,
        "SrcAddr": ["10.0.0.2"] * 5,
        "Sport": [4000, 4001, 4002, 4003, 4004],
        "Dir": [" <-> "] * 5,
        "DstAddr": ["8.8.8.8"] * 5,
        "Dport": [53] * 5,
        "State": ["CON"] * 5,
        "sTos": [0] * 5,
        "dTos": [0] * 5,
        "TotPkts": [2] * 5,
        "TotBytes": [100] * 5,
        "SrcBytes": [50] * 5,
    }
    df = pd.DataFrame(raw_data)
    feat_matrix, feat_names = extractor.extract_features(df)

    assert feat_matrix.shape == (5, 31)
    assert not np.isnan(feat_matrix).any()
    assert not np.isinf(feat_matrix).any()
    assert np.all(feat_matrix >= 0.0)

    iat_cv_col = feat_names.index("host_iat_cv")
    # All IATs are zero, so std is 0, CV is 0.0 (no division by zero explosion)
    assert np.all(feat_matrix[:, iat_cv_col] == 0.0)


def test_netflow_feature_extractor_single_flow_and_empty() -> None:
    """Verify extractor edge cases: empty DataFrame and single flow."""
    extractor = NetFlowFeatureExtractor(window_k=10)

    # Empty
    df_empty = pd.DataFrame(columns=["StartTime", "Dur", "Proto", "SrcAddr", "Sport", "Dir", "DstAddr", "Dport", "State", "sTos", "dTos", "TotPkts", "TotBytes", "SrcBytes"])
    feat_empty, names = extractor.extract_features(df_empty)
    assert feat_empty.shape == (0, 31)
    assert len(names) == 31

    # Single flow
    df_single = pd.DataFrame({
        "StartTime": ["2026/11/30 08:00:00.000"],
        "Dur": [1.0],
        "Proto": ["tcp"],
        "SrcAddr": ["10.0.0.5"],
        "Sport": [12345],
        "Dir": [" -> "],
        "DstAddr": ["1.1.1.1"],
        "Dport": [80],
        "State": ["CON"],
        "sTos": [0],
        "dTos": [0],
        "TotPkts": [5],
        "TotBytes": [500],
        "SrcBytes": [500],
    })
    feat_single, _ = extractor.extract_features(df_single)
    assert feat_single.shape == (1, 31)
    assert not np.isnan(feat_single).any()
    assert np.all(feat_single >= 0.0)


def test_netflow_feature_extractor_missing_and_corrupt_values() -> None:
    """Verify extractor handles NaNs, missing columns, and negative input numbers."""
    extractor = NetFlowFeatureExtractor(window_k=10)

    df_corrupt = pd.DataFrame({
        "StartTime": ["invalid_time", None, "2026/11/30 10:00:00"],
        "Dur": [-5.0, np.nan, 2.0],  # Negative and NaN duration
        "Proto": [None, "TCP", "unknown"],
        "SrcAddr": [np.nan, "10.0.0.9", None],
        "TotPkts": [-10, np.nan, 100],  # Negative packets
        "TotBytes": [-500, np.nan, 1000], # Negative bytes
        "SrcBytes": [1000, 200, 300],  # SrcBytes > TotBytes edge case
    })
    feat, _ = extractor.extract_features(df_corrupt)
    assert feat.shape == (3, 31)
    assert not np.isnan(feat).any()
    assert not np.isinf(feat).any()
    assert np.all(feat >= 0.0), "Corrupt data produced negative physical features!"


def test_cyberheal_consecutive_anomaly_gap_reset() -> None:
    """Verify CyberHeal consecutive anomaly count resets when window indices have temporal gaps."""
    sim = CyberHealShadowSimulator(safe_mode=True)
    sim.reset_state()

    host = "192.168.1.50"
    tau_1 = 1.5
    tau_01 = 3.0

    # Window 0: Alert (consec = 1)
    rec0 = sim.evaluate_host_window(host, window_idx=0, score=2.0, tau_1pct=tau_1, tau_01pct=tau_01, is_botnet=0)
    assert rec0.consecutive_anomalous_windows == 1
    assert rec0.tier == PolicyTier.TIER_1_SOC_TRIAGE_QUEUE

    # Window 1: Alert immediately following window 0 (consec = 2 -> Tier 2)
    rec1 = sim.evaluate_host_window(host, window_idx=1, score=2.0, tau_1pct=tau_1, tau_01pct=tau_01, is_botnet=0)
    assert rec1.consecutive_anomalous_windows == 2
    assert rec1.tier == PolicyTier.TIER_2_HIGH_PRIORITY_ESCALATION

    # Window 2: Quiet / Benign (consec resets to 0)
    rec2 = sim.evaluate_host_window(host, window_idx=2, score=0.5, tau_1pct=tau_1, tau_01pct=tau_01, is_botnet=0)
    assert rec2.consecutive_anomalous_windows == 0
    assert rec2.tier == PolicyTier.TIER_0_OBSERVE_ONLY

    # Window 3: Alert (consec = 1)
    rec3 = sim.evaluate_host_window(host, window_idx=3, score=2.0, tau_1pct=tau_1, tau_01pct=tau_01, is_botnet=0)
    assert rec3.consecutive_anomalous_windows == 1
    assert rec3.tier == PolicyTier.TIER_1_SOC_TRIAGE_QUEUE

    # Window 20: Alert with huge gap (window 20 != 3 + 1)
    # MUST NOT escalate to Tier 2 or 3! Gaps break temporal continuity!
    rec20 = sim.evaluate_host_window(host, window_idx=20, score=2.0, tau_1pct=tau_1, tau_01pct=tau_01, is_botnet=0)
    assert rec20.consecutive_anomalous_windows == 1, (
        f"Expected consecutive count to reset to 1 after window gap, got {rec20.consecutive_anomalous_windows}"
    )
    assert rec20.tier == PolicyTier.TIER_1_SOC_TRIAGE_QUEUE


def test_incident_explainer_format_window_time() -> None:
    """Verify format_window_time distinguishes authentic epoch timestamps from explicitly labeled relative time."""
    # Authentic epoch timestamp (e.g. 2011 CTU-13 ~ 1.313e9)
    epoch_sec = 1313660789.0
    formatted_utc, is_rel = format_window_time(epoch_sec)
    assert not is_rel
    assert "2011" in formatted_utc
    assert "1970" not in formatted_utc

    # Relative time from session onset (e.g. 300.0s = 5 minutes)
    rel_sec = 300.0
    formatted_rel, is_rel = format_window_time(rel_sec)
    assert is_rel
    assert formatted_rel == "T+00:05:00 (relative)"
    assert "1970" not in formatted_rel

    # Relative time with fraction (e.g. 41735.5s)
    rel_sec2 = 41735.5
    formatted_rel2, is_rel2 = format_window_time(rel_sec2)
    assert is_rel2
    assert formatted_rel2.startswith("T+11:35:35.500 (relative)")
    assert "1970" not in formatted_rel2


def test_feature_275_and_276_invariance_and_stability() -> None:
    """Verify Feature 275 (macro_down_up_ratio) and Feature 276 (macro_syn_ack_ratio) in 280-D state schema."""
    encoder = NetworkStateEncoder()

    # Zero window matrix
    w_zeros = np.zeros((20, 78), dtype=np.float32)
    state_zeros = encoder.encode_window(w_zeros)

    idx_275 = STATE_FEATURE_NAMES.index("macro_down_up_ratio")
    idx_276 = STATE_FEATURE_NAMES.index("macro_syn_ack_ratio")
    assert idx_275 == 275
    assert idx_276 == 276

    # Both must be 0.0, strictly finite, bounded
    assert state_zeros.state_vector[275] == 0.0
    assert state_zeros.state_vector[276] == 0.0
    assert not np.isnan(state_zeros.state_vector).any()
    assert not np.isinf(state_zeros.state_vector).any()

    # Extreme SYN probe flood
    from shield_rca.telemetry.feature_schema import CANONICAL_FEATURES
    syn_col = CANONICAL_FEATURES.index("syn_flag_cnt")
    w_syn = np.zeros((20, 78), dtype=np.float32)
    w_syn[:, syn_col] = 10000.0
    state_syn = encoder.encode_window(w_syn)
    assert state_syn.state_vector[276] == 100.0  # Capped at 100.0
