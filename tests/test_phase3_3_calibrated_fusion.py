"""Unit tests for TRINETRA Phase 3.3 Calibrated Signal Fusion & Behavioral Scorer."""

import numpy as np
import pandas as pd
import pytest

from shield_rca.evaluation.entity_behavioural_scorer import EntityBehaviouralScorer
from shield_rca.threat_intel.calibrated_fusion import CalibratedTailFusion


def test_ecdf_tail_surprise_mapping() -> None:
    """Test Empirical CDF calibration converts scores into proper tail surprise without leakage."""
    rng = np.random.RandomState(42)
    benign_val = rng.normal(loc=0.0, scale=1.0, size=1000).astype(np.float32)

    fusion = CalibratedTailFusion(fusion_mode="max_tail")
    fusion.fit({"channel_a": benign_val})

    # Test median score (~0.0) -> p ~ 0.50 -> surprise -log10(0.50) ~ 0.30
    normal_score = np.array([0.0], dtype=np.float32)
    t_normal = fusion.transform_channel_tail_surprise(normal_score, "channel_a")[0]
    assert 0.20 <= t_normal <= 0.40, f"Expected surprise ~0.30 for median score, got {t_normal}"

    # Test extreme outlier (+5.0) -> p <= 1e-4 -> surprise >= 4.0
    outlier_score = np.array([5.0], dtype=np.float32)
    t_outlier = fusion.transform_channel_tail_surprise(outlier_score, "channel_a")[0]
    assert t_outlier >= 3.0, f"Expected high surprise for extreme outlier, got {t_outlier}"


def test_dilution_resistance() -> None:
    """Invariant: Max-tail fusion must NOT dilute an extreme anomaly in one channel with noise in another."""
    rng = np.random.RandomState(42)
    benign_val_1 = rng.normal(0, 1, 500).astype(np.float32)
    benign_val_2 = rng.normal(0, 1, 500).astype(np.float32)

    fusion = CalibratedTailFusion(fusion_mode="max_tail")
    fusion.fit({"signal_strong": benign_val_1, "signal_noise": benign_val_2})

    # Sample where signal_strong has severe outlier (+6 sigma) but signal_noise is pure mean (0 sigma)
    test_scores = {
        "signal_strong": np.array([6.0], dtype=np.float32),
        "signal_noise": np.array([0.0], dtype=np.float32),
    }

    fused = fusion.fuse(test_scores)[0]
    surprise_strong = fusion.transform_channel_tail_surprise(test_scores["signal_strong"], "signal_strong")[0]

    # Dilution resistance: Fused score must equal the maximum surprise (not diluted by signal_noise)
    assert fused == surprise_strong, f"Signal dilution detected! Fused {fused} != strong surprise {surprise_strong}"
    assert fused >= 3.5, f"Expected strong fused surprise, got {fused}"


def test_entity_behavioural_scorer_synthesis() -> None:
    """Test flow-level feature extraction and window pooling on CIC-IDS2017 schema."""
    n_flows = 60
    rng = np.random.RandomState(42)

    df = pd.DataFrame(
        {
            " Destination Port": rng.choice([80, 443, 8080, 53], size=n_flows),
            " Flow Duration": rng.exponential(1000, size=n_flows),
            " Total Fwd Packets": rng.randint(1, 50, size=n_flows),
            " Total Backward Packets": rng.randint(0, 50, size=n_flows),
            "Total Length of Fwd Packets": rng.randint(100, 5000, size=n_flows),
            " Total Length of Bwd Packets": rng.randint(0, 5000, size=n_flows),
            " Flow IAT Mean": rng.exponential(100, size=n_flows),
            " Flow IAT Std": rng.exponential(50, size=n_flows),
            "Fwd IAT Mean": rng.exponential(100, size=n_flows),
            "Fwd IAT Std": rng.exponential(50, size=n_flows),
            "Bwd IAT Mean": rng.exponential(100, size=n_flows),
            "Bwd IAT Std": rng.exponential(50, size=n_flows),
            " SYN Flag Count": rng.choice([0, 1], size=n_flows),
            " FIN Flag Count": rng.choice([0, 1], size=n_flows),
            " RST Flag Count": rng.choice([0, 1], size=n_flows),
            " PSH Flag Count": rng.choice([0, 1], size=n_flows),
            " ACK Flag Count": rng.choice([0, 1], size=n_flows),
            "Active Mean": rng.exponential(50, size=n_flows),
            "Idle Mean": rng.exponential(500, size=n_flows),
            "Flow Bytes/s": rng.exponential(1000, size=n_flows),
            "Flow Packets/s": rng.exponential(10, size=n_flows),
            "Packet Length Variance": rng.exponential(500, size=n_flows),
            "Init_Win_bytes_forward": rng.randint(0, 65535, size=n_flows),
        }
    )

    scorer = EntityBehaviouralScorer(random_state=42)
    features = scorer.extract_features(df)
    assert features.shape == (n_flows, len(scorer.FEATURE_NAMES))
    assert not np.isnan(features).any()

    # Fit on benign prefix and score
    scorer.fit(features[:40], target_fpr=0.05)
    flow_scores = scorer.score_flows(df)
    assert len(flow_scores) == n_flows

    # Pool into macro windows of size 20, stride 10
    # For 60 flows: start 0->[0:20], 10->[10:30], 20->[20:40], 30->[30:50], 40->[40:60] = 5 windows
    win_scores = scorer.score_macro_windows(df, window_size=20, stride=10, aggregation="max")
    assert len(win_scores) == 5
    assert not np.isnan(win_scores).any()
