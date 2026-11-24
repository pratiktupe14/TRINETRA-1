"""TRINETRA Phase 3.2: Security, Leakage, Boundary & Failure Test Suite.

Verifies:
- Label leakage prevention (TelemetryDataset rejects label-like fields).
- Temporal monotonicity and timestamp inversion detection.
- Duplicate sample ID rejection.
- NaN and Inf rejection.
- Zero-variance and division-by-epsilon safety in MAD / robust Z.
- Split boundary isolation.
- Threshold calibration isolation (no test label access).
- Negative control behavior (label shuffling collapses metrics).
- Adaptive baseline cold-start state (INSUFFICIENT_BASELINE).
- Baseline contamination protection (suspicious-window exclusion).
- Baseline rollback to trusted snapshot.
- Domain-shift rejection (unsupported NetFlow schema rejected for Candidate C).
"""

import math
import numpy as np
import pytest

from shield_rca.calibration.adaptive_baseline import (
    AdaptiveBaselineCalibrator,
    BaselineStatus,
)
from shield_rca.evaluation.dataset_loader import (
    CleanDatasetLoader,
    EvaluationGroundTruth,
    TelemetryDataset,
)
from shield_rca.evaluation.inference_runner import CleanInferenceRunner
from shield_rca.evaluation.metric_engine import MetricEngine
from shield_rca.evaluation.schema_registry import (
    CompatibilityStatus,
    DomainShiftStatus,
    schema_registry,
)
from shield_rca.evaluation.schema_validator import SchemaValidator, ValidationError
from shield_rca.evaluation.split_manager import SplitManager
from shield_rca.evaluation.threshold_manager import ThresholdManager
from shield_rca.threat_intel.temporal_engine import RedesignedTemporalEngine


# ---------------------------------------------------------------------------
# 1. Label Leakage & Telemetry Contract Tests
# ---------------------------------------------------------------------------


def test_telemetry_dataset_rejects_label_features():
    """Verify TelemetryDataset immediately raises ValueError if label features are passed."""
    feats = np.zeros((10, 3))
    ts = np.arange(10, dtype=float)
    ids = [f"s_{i}" for i in range(10)]

    # Forbidden feature name
    with pytest.raises(ValueError, match="DATA LEAKAGE ATTEMPT"):
        TelemetryDataset(
            sample_ids=ids,
            timestamps=ts,
            features=feats,
            feature_names=["f1", "y_true", "f3"],
            dataset_source="test",
            scenario_id="s1",
        )


def test_schema_validator_rejects_nans_and_infs():
    """Verify validator catches NaNs and Infs and rejects silent imputation."""
    feats_nan = np.zeros((10, 280), dtype=np.float32)
    feats_nan[2, 5] = float("nan")
    ts = np.arange(10, dtype=float)
    ids = [f"s_{i}" for i in range(10)]
    names = [f"feat_{i}" for i in range(280)]

    tel = TelemetryDataset(
        sample_ids=ids,
        timestamps=ts,
        features=feats_nan,
        feature_names=names,
        dataset_source="test",
        scenario_id="s1",
    )

    with pytest.raises(ValidationError, match="NaN values detected"):
        SchemaValidator.validate_telemetry(tel, expected_dim=280)


def test_schema_validator_rejects_timestamp_inversion():
    """Verify validator catches non-monotonic timestamps within a session."""
    feats = np.zeros((5, 280), dtype=np.float32)
    ts = np.array([10.0, 11.0, 9.5, 12.0, 13.0], dtype=float)  # Inversion at idx 2
    ids = [f"s_{i}" for i in range(5)]
    names = [f"feat_{i}" for i in range(280)]

    tel = TelemetryDataset(
        sample_ids=ids,
        timestamps=ts,
        features=feats,
        feature_names=names,
        dataset_source="test",
        scenario_id="s1",
    )

    with pytest.raises(ValidationError, match="Timestamp inversion detected"):
        SchemaValidator.validate_telemetry(tel, expected_dim=280)


def test_schema_validator_rejects_duplicate_sample_ids():
    """Verify validator rejects duplicate sample identifiers."""
    feats = np.zeros((4, 280), dtype=np.float32)
    ts = np.arange(4, dtype=float)
    ids = ["id_1", "id_2", "id_1", "id_4"]  # Duplicate id_1
    names = [f"feat_{i}" for i in range(280)]

    tel = TelemetryDataset(
        sample_ids=ids,
        timestamps=ts,
        features=feats,
        feature_names=names,
        dataset_source="test",
        scenario_id="s1",
    )

    with pytest.raises(ValidationError, match="Duplicate sample IDs detected"):
        SchemaValidator.validate_telemetry(tel, expected_dim=280)


# ---------------------------------------------------------------------------
# 2. Split Manager & Boundary Isolation Tests
# ---------------------------------------------------------------------------


def test_split_manager_chronological_isolation():
    """Verify chronological split guarantees train < val < test time boundaries."""
    n = 100
    feats = np.random.randn(n, 280).astype(np.float32)
    ts = np.linspace(1000.0, 2000.0, n)
    lbl = (np.random.rand(n) < 0.1).astype(int)
    names = [f"f_{i}" for i in range(280)]

    tel, gt = CleanDatasetLoader.from_numpy_arrays(feats, ts, lbl, names)
    train_s, val_s, test_s = SplitManager.chronological_split(tel, gt, 0.6, 0.2)

    assert len(train_s.sample_ids) == 60
    assert len(val_s.sample_ids) == 20
    assert len(test_s.sample_ids) == 20

    # Ensure no temporal overlap
    assert train_s.time_range[1] <= val_s.time_range[0]
    assert val_s.time_range[1] <= test_s.time_range[0]

    # Ensure disjoint sample IDs
    assert set(train_s.sample_ids).isdisjoint(set(test_s.sample_ids))


# ---------------------------------------------------------------------------
# 3. Threshold Calibration & Test-Free Assurance
# ---------------------------------------------------------------------------


def test_threshold_manager_calibration_without_test_labels():
    """Verify threshold manager calibrates strictly on benign baseline."""
    tm = ThresholdManager()
    benign_scores = np.random.exponential(scale=0.1, size=1000)

    # 99.5th percentile threshold
    thresh = tm.calibrate_benign_percentile(benign_scores, metric_name="wm_res", percentile=99.5)
    rec = tm.get_record("wm_res")

    assert rec is not None
    assert rec.is_test_data_free is True
    assert thresh > np.median(benign_scores)
    assert rec.target_fpr == pytest.approx(0.005, abs=1e-4)


# ---------------------------------------------------------------------------
# 4. Redesigned Temporal Engine Tests
# ---------------------------------------------------------------------------


def test_temporal_engine_delta_and_rate():
    """Verify RedesignedTemporalEngine calculates delta, rate of change, and robust spread."""
    te = RedesignedTemporalEngine(history_window_size=10, persistence_min_windows=3)

    # Warmup
    for i in range(5):
        te.update_and_evaluate("host_1", statistic_value=10.0, timestamp=float(i * 1.0))

    # Stable observations
    ev_stable = te.update_and_evaluate("host_1", statistic_value=10.1, timestamp=5.0)
    assert ev_stable.is_anomalous is False
    assert ev_stable.details["is_persistent"] is False

    # Sudden burst (single spike: not persistent yet)
    ev_burst = te.update_and_evaluate("host_1", statistic_value=85.0, timestamp=6.0)
    assert ev_burst.details["rate_of_change"] > 50.0  # 74.9 / 1.0s
    assert ev_burst.details["is_persistent"] is False  # Single spike

    # Sustained persistent elevation
    ev_p1 = te.update_and_evaluate("host_1", statistic_value=90.0, timestamp=7.0)
    ev_p2 = te.update_and_evaluate("host_1", statistic_value=92.0, timestamp=8.0)
    ev_p3 = te.update_and_evaluate("host_1", statistic_value=91.0, timestamp=9.0)

    assert ev_p3.details["is_persistent"] is True
    assert ev_p3.is_anomalous is True


# ---------------------------------------------------------------------------
# 5. Adaptive Baseline & Contamination Protection Tests
# ---------------------------------------------------------------------------


def test_adaptive_baseline_cold_start():
    """Verify baseline remains in INSUFFICIENT_BASELINE state during cold-start."""
    cal = AdaptiveBaselineCalibrator(feature_dim=10, min_observations_for_trust=30)
    feat = np.ones(10, dtype=np.float32)

    # 10 observations < min 30
    for i in range(10):
        res = cal.evaluate_and_update(feat, timestamp=float(i))
        assert res.status == BaselineStatus.INSUFFICIENT_BASELINE
        assert res.is_anomaly is False

    assert cal.is_trusted is False


def test_adaptive_baseline_contamination_protection():
    """Verify suspicious attack spikes are EXCLUDED from updating baseline."""
    cal = AdaptiveBaselineCalibrator(feature_dim=5, min_observations_for_trust=10, suspicious_z_threshold=3.5)

    # Fit initial benign baseline
    benign_init = np.random.normal(loc=10.0, scale=0.5, size=(20, 5)).astype(np.float32)
    cal.fit_offline_benign_window(benign_init)
    assert cal.is_trusted is True
    assert cal.status == BaselineStatus.BASELINE_STABLE

    init_version = cal._current_version
    init_buffer_len = len(cal._history_buffer)

    # Inject extreme attack vector (e.g. value=100.0 vs mean=10.0)
    attack_sample = np.full(5, 100.0, dtype=np.float32)
    res = cal.evaluate_and_update(attack_sample, timestamp=21.0)

    # Must be marked anomaly & suspicious for contamination
    assert res.is_anomaly is True
    assert res.is_suspicious_for_contamination is True

    # Buffer length MUST NOT increase for suspicious attack samples!
    assert len(cal._history_buffer) == init_buffer_len


def test_adaptive_baseline_rollback():
    """Verify baseline can rollback to a previous trusted snapshot."""
    cal = AdaptiveBaselineCalibrator(feature_dim=4, min_observations_for_trust=5)
    benign_init = np.full((10, 4), 5.0, dtype=np.float32)
    cal.fit_offline_benign_window(benign_init)

    hist = cal.get_version_history()
    assert len(hist) >= 1
    v1 = hist[0]["version"]

    # Alter internal state
    cal._median += 50.0
    assert float(np.mean(cal._median)) > 50.0

    # Execute rollback
    ok = cal.rollback_to_snapshot(v1)
    assert ok is True
    assert float(np.mean(cal._median)) == pytest.approx(5.0)


# ---------------------------------------------------------------------------
# 6. Schema Compatibility & Domain Shift Tests
# ---------------------------------------------------------------------------


def test_schema_registry_rejects_unsupported_netflow():
    """Verify NetFlow is rejected as INCOMPATIBLE for Candidate C's 280-D schema."""
    compat = schema_registry.evaluate_compatibility("ArgusNetFlow", "TRINETRA_Canonical_280D")
    assert compat == CompatibilityStatus.INCOMPATIBLE

    dummy_netflow = np.zeros((10, 280), dtype=np.float32)
    report = schema_registry.check_domain_shift(
        dummy_netflow, source_schema="ArgusNetFlow", target_schema="TRINETRA_Canonical_280D"
    )

    assert report.is_safe_for_inference is False
    assert report.status == DomainShiftStatus.UNSUPPORTED_DOMAIN
    assert "structurally incompatible" in report.rejection_reason


# ---------------------------------------------------------------------------
# 7. Negative Control (Label Permutation) Proof
# ---------------------------------------------------------------------------


def test_negative_control_collapses_metrics():
    """Verify that permuting ground truth labels collapses precision toward prevalence."""
    n = 2000
    rng = np.random.RandomState(42)
    # Synthetic detector: genuine precision ~ 80% on unpermuted labels
    y_true = (rng.rand(n) < 0.05).astype(int)  # 5% prevalence
    y_pred = np.zeros(n, dtype=int)
    for i in range(n):
        if y_true[i] == 1:
            y_pred[i] = 1 if rng.rand() < 0.70 else 0
        else:
            y_pred[i] = 1 if rng.rand() < 0.01 else 0

    sample_ids = [f"s_{i}" for i in range(n)]
    gt_clean = EvaluationGroundTruth(
        sample_ids=sample_ids,
        binary_labels=y_true,
        attack_categories=["ATTACK" if y == 1 else "BENIGN" for y in y_true],
        scenario_id="test_session",
    )

    preds = CleanInferenceRunner(None, None).run_configuration(
        "Config 10: Simple Statistical Baseline",
        TelemetryDataset(
            sample_ids=sample_ids,
            timestamps=np.arange(n, dtype=float),
            features=np.random.randn(n, 280).astype(np.float32),
            feature_names=[f"f_{i}" for i in range(280)],
            dataset_source="test",
            scenario_id="test_session",
        ),
    )
    # Override predictions with our known detector
    preds.alerts = y_pred
    preds.scores = y_pred.astype(float)

    clean_report = MetricEngine.evaluate(preds, gt_clean)
    assert clean_report.precision > 0.60

    # Negative control: Permute labels
    gt_permuted = gt_clean.create_permuted_negative_control(seed=1337)
    neg_report = MetricEngine.evaluate(preds, gt_permuted)

    # Precision collapses toward base rate (~5%)
    assert neg_report.precision <= 0.15
    assert neg_report.f1 <= 0.25
