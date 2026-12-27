"""Unit tests for TRINETRA Phase 3.4: True 5-Min Host Episodes, Explainable Attribution & CyberHeal Shadow Simulation."""

import json
import numpy as np
import pandas as pd
import pytest

from shield_rca.cyberheal import CyberHealShadowSimulator, PolicyTier, SimulatedContainmentRecord
from shield_rca.evaluation.host_level_aggregator import HostLevelAggregator
from shield_rca.explainability import ExplainableIncidentCard, IncidentExplainer, QuantitativeEvidenceDriver
from shield_rca.netflow_surrogate.surrogate_model import NetFlowSurrogateModel


def test_true_5min_windowing_multi_hour_timespan() -> None:
    """Verify that timestamp conversion accurately captures hours of traffic and does not collapse into window 0."""
    # Create timestamps spanning 3 hours (10,800 seconds) in ISO format
    start_ts = pd.Timestamp("2026-11-25 10:00:00")
    timestamps = [
        str(start_ts + pd.Timedelta(seconds=s))
        for s in [0, 150, 305, 600, 1800, 3600, 7200, 10800]
    ]
    # Corresponding window indices for 300s windows:
    # 0s -> 0
    # 150s -> 0
    # 305s -> 1
    # 600s -> 2
    # 1800s -> 6
    # 3600s -> 12
    # 7200s -> 24
    # 10800s -> 36

    aggregator = HostLevelAggregator(window_seconds=300.0)
    times_sec = aggregator.parse_timestamps(pd.Series(timestamps))

    # Assert accurate elapsed span
    elapsed = float(times_sec[-1] - times_sec[0])
    assert abs(elapsed - 10800.0) < 1.0, f"Expected 10800.0s elapsed, got {elapsed}"

    # Verify window indices
    window_indices = np.floor((times_sec - times_sec[0]) / 300.0).astype(int)
    expected_indices = [0, 0, 1, 2, 6, 12, 24, 36]
    np.testing.assert_array_equal(window_indices, expected_indices)


def test_ttd_calculation_and_never_detected_tracking() -> None:
    """Verify TTD (Time-To-First-Detection) correctly computes elapsed time and flags undetected botnets."""
    aggregator = HostLevelAggregator(window_seconds=300.0, aggregation="max")

    # Host 1: First malicious flow at t=100s (window 0). Alerts at window 2 (t=600s). TTD = 500s = 8.33m
    # Host 2: First malicious flow at t=200s (window 0). Never alerts (score 0.2 < threshold 0.5).
    # Host 3: Pure benign.
    times = np.array([100.0, 600.0, 200.0, 800.0, 150.0], dtype=float)
    hosts = np.array(["10.0.0.1", "10.0.0.1", "10.0.0.2", "10.0.0.2", "10.0.0.3"])
    scores = np.array([0.1, 0.9, 0.2, 0.3, 0.1], dtype=float)
    is_bot = np.array([1, 1, 1, 1, 0], dtype=int)

    host_df = aggregator.aggregate_flows(times, hosts, scores, is_bot)
    results = aggregator.evaluate_host_windows(host_df, flow_calibrated_threshold=0.5)

    assert results["Mean_TTD_Minutes"] is not None
    # Host 1 malicious start = 100s, alert window 2 start = 600s -> 500s = 8.33 min
    assert abs(results["Mean_TTD_Minutes"] - (500.0 / 60.0)) < 0.1
    assert results["Causal_Window_TTD_Min"] is not None
    # Causal tumbling window latency: window 1 ends at 700s, bot starts at 100s -> 600s = 10.0 min > 0
    assert results["Causal_Window_TTD_Min"] > 0.0
    assert abs(results["Causal_Window_TTD_Min"] - 10.0) < 0.1
    assert results["Window_Index_Lag"] == 1.0
    assert results["Never_Detected_Hosts"] == 1


def test_explainable_incident_card_drivers_and_serialization() -> None:
    """Verify IncidentExplainer calculates exact numeric feature drivers and exports valid JSON and Markdown."""
    explainer = IncidentExplainer()

    feature_names = [f"feat_{i}" for i in range(14)]
    # Fit baseline with normal distribution
    rng = np.random.RandomState(42)
    benign_matrix = rng.normal(loc=10.0, scale=2.0, size=(1000, 14)).astype(np.float32)
    explainer.fit_baseline("ArgusNetFlow_14D", benign_matrix, feature_names)

    # Anomaly vector with extreme spikes on feat_0 and feat_3
    anomaly_vec = np.ones(14, dtype=np.float32) * 10.0
    anomaly_vec[0] = 50.0  # huge spike
    anomaly_vec[3] = 0.1   # sharp drop

    card = explainer.explain_incident(
        domain="ArgusNetFlow_14D",
        incident_id="INC-2026-TEST",
        src_addr="147.32.84.165",
        window_idx=5,
        anomaly_score=0.985,
        calibrated_threshold=0.620,
        feature_vector=anomaly_vec,
        consecutive_anomalous_windows=2,
        window_history_scores=[0.2, 0.4, 0.7, 0.8, 0.985],
        ground_truth_label=1,
    )

    assert card.incident_id == "INC-2026-TEST"
    assert card.temporal_progression_status == "ESCALATING"
    assert len(card.top_quantitative_evidence) <= 5
    assert card.top_quantitative_evidence[0].feature_name == "feat_0"
    assert card.top_quantitative_evidence[0].observed_value == 50.0
    assert card.top_quantitative_evidence[0].deviation_in_mads > 10.0

    # Test JSON serialization
    json_str = card.to_json()
    parsed = json.loads(json_str)
    assert parsed["incident_id"] == "INC-2026-TEST"
    assert len(parsed["top_quantitative_evidence"]) > 0

    # Test Markdown formatting
    md = card.to_markdown()
    assert "# Incident Card: `INC-2026-TEST`" in md
    assert "147.32.84.165" in md
    assert "ESCALATING" in md


def test_incident_explainer_unsupported_domain_guard() -> None:
    """Verify IncidentExplainer handles uncalibrated or unsupported domains safely."""
    explainer = IncidentExplainer()
    card = explainer.explain_incident(
        domain="UnknownTelemetry_999D",
        incident_id="INC-FAIL",
        src_addr="10.1.1.1",
        window_idx=0,
        anomaly_score=0.9,
        calibrated_threshold=0.5,
        feature_vector=np.zeros(10),
    )
    assert card.domain_guardrail_status == "UNSUPPORTED_DOMAIN"
    assert len(card.top_quantitative_evidence) == 0


def test_cyberheal_shadow_simulator_safe_mode_enforcement() -> None:
    """Verify CyberHealShadowSimulator strictly blocks live actuators under SAFE_MODE=True."""
    # Attempting to initialize with safe_mode=False must raise RuntimeError
    with pytest.raises(RuntimeError, match="CRITICAL VIOLATION"):
        CyberHealShadowSimulator(safe_mode=False)

    # Valid initialization
    sim = CyberHealShadowSimulator(safe_mode=True)
    assert sim.safe_mode is True

    # Check Tier assignment and dry-run blocking
    # 1st alert: Tier 1
    r1 = sim.evaluate_host_window("10.0.0.5", 0, score=0.6, tau_1pct=0.5, tau_01pct=0.8, is_botnet=1)
    assert r1.tier == PolicyTier.TIER_1_SOC_TRIAGE_QUEUE
    assert r1.execution_status == "SOC_TRIAGE_QUEUED"

    # 2nd alert: Tier 2
    r2 = sim.evaluate_host_window("10.0.0.5", 1, score=0.65, tau_1pct=0.5, tau_01pct=0.8, is_botnet=1)
    assert r2.tier == PolicyTier.TIER_2_HIGH_PRIORITY_ESCALATION

    # 3rd alert: Tier 3 (must be DRY_RUN_BLOCKED_SAFE_MODE)
    r3 = sim.evaluate_host_window("10.0.0.5", 2, score=0.70, tau_1pct=0.5, tau_01pct=0.8, is_botnet=1)
    assert r3.tier == PolicyTier.TIER_3_SIMULATED_CONTAINMENT_PROPOSAL
    assert r3.execution_status == "DRY_RUN_BLOCKED_SAFE_MODE"
    assert "DYNAMIC_ISOLATION_VLAN" in r3.proposed_containment_action
    assert "RESTORE_DEFAULT_VLAN" in r3.rollback_plan
    assert len(r3.verification_criteria) > 0


def test_cyberheal_blast_radius_safety_verdict() -> None:
    """Verify audit_scenario_blast_radius strictly prohibits autonomous containment if any benign host reaches Tier 3."""
    sim = CyberHealShadowSimulator(safe_mode=True)

    # DataFrame where benign host is flagged repeatedly into Tier 3
    host_df = pd.DataFrame([
        {"src_addr": "192.168.1.10", "window_idx": 0, "host_score": 0.9, "is_botnet": 0},
        {"src_addr": "192.168.1.10", "window_idx": 1, "host_score": 0.9, "is_botnet": 0},
        {"src_addr": "192.168.1.10", "window_idx": 2, "host_score": 0.9, "is_botnet": 0},
        {"src_addr": "10.0.0.99", "window_idx": 0, "host_score": 0.1, "is_botnet": 1},
    ])

    metrics, _ = sim.audit_scenario_blast_radius(
        host_df=host_df,
        tau_1pct=0.5,
        tau_01pct=0.8,
        raw_flow_count=1000,
        scenario_label="Test Scenario",
    )

    assert metrics["Benign_Hosts_Disrupted_If_Tier3_AutoBlocked"] == 1
    assert metrics["Autonomous_Containment_Verdict"] == "PROHIBITED (EXCESSIVE BENIGN BLAST RADIUS)"


def test_binary_feature_no_mad_explosion_and_model_grounded_delta() -> None:
    """Verify binary features never produce MAD division explosions and model delta direction is consistent."""
    explainer = IncidentExplainer()

    feature_names = ["is_tcp", "is_udp", "is_well_known_dport", "dur", "flow_rate"]
    # 3 binary features {0, 1} and 2 continuous
    X_benign = np.array([
        [1.0, 0.0, 1.0, 0.001, 10.0],
        [1.0, 0.0, 1.0, 0.002, 12.0],
        [1.0, 0.0, 1.0, 0.001, 15.0],
        [0.0, 1.0, 0.0, 0.003, 8.0],
        [1.0, 0.0, 1.0, 0.002, 11.0],
    ], dtype=np.float32)

    explainer.fit_baseline("ArgusNetFlow_14D", X_benign, feature_names)

    # Anomaly vector
    obs = np.array([0.0, 1.0, 0.0, 50.0, 500.0], dtype=np.float32)

    # Mock surrogate model with predict_scores
    class MockModel:
        def predict_scores(self, X: np.ndarray) -> np.ndarray:
            # Model score is heavily influenced by dur (idx 3) and is_udp (idx 1)
            return (X[:, 3] * 0.1 + X[:, 1] * 2.0).astype(np.float32)

    card = explainer.explain_netflow_incident(
        incident_id="INC-BINARY-TEST",
        src_addr="192.168.1.50",
        observed_features=obs,
        calibrated_score=15.0,
        calibrated_threshold=5.0,
        window_start_sec=100.0,
        window_end_sec=400.0,
        model=MockModel(),
        source_prediction_index=42,
    )

    assert card.generated_by_script is True
    assert card.source_prediction_index == 42
    assert len(card.top_quantitative_evidence) > 0

    for driver in card.top_quantitative_evidence:
        # Binary features must have is_binary=True and zero MAD explosion
        if driver.is_binary:
            assert driver.deviation_in_mads == 0.0
            assert "rate:" in driver.benign_reference
        else:
            assert driver.deviation_in_mads <= 50.0  # cleanly capped, never 10,000x or 2,620,000x

        # Assert direction strictly matches model delta sign
        if driver.model_score_delta > 0:
            assert driver.contribution_direction == "INCREASES_RISK"
        elif driver.model_score_delta < 0:
            assert driver.contribution_direction == "DECREASES_RISK"


def test_top3_mean_aggregation_and_causal_ttd() -> None:
    """Verify Top-3 Mean aggregation computes exact top 3 flow averages and Causal TTD is > 0."""
    aggregator = HostLevelAggregator(window_seconds=300.0, aggregation="top3_mean")

    # Host with 5 flows in window 0 with scores: [0.1, 0.8, 0.9, 0.3, 0.7]
    # Top 3 are: 0.9, 0.8, 0.7 -> mean = 0.80
    times = np.array([10.0, 20.0, 30.0, 40.0, 50.0], dtype=float)
    hosts = np.array(["10.0.0.99"] * 5)
    scores = np.array([0.1, 0.8, 0.9, 0.3, 0.7], dtype=float)
    is_bot = np.array([1, 1, 1, 1, 1], dtype=int)

    host_df = aggregator.aggregate_flows(times, hosts, scores, is_bot)
    assert len(host_df) == 1
    assert abs(host_df["host_score"].iloc[0] - 0.80) < 1e-4

    results = aggregator.evaluate_host_windows(host_df, flow_calibrated_threshold=0.50)
    assert results["Host_Detection_Rate"] == "100.00%"
    assert results["Causal_Window_TTD_Min"] > 0.0
    # Window ends at 310s, first flow at 10s -> 300s = 5.0m
    assert abs(results["Causal_Window_TTD_Min"] - 5.0) < 0.1
    assert results["Window_Index_Lag"] == 0.0

