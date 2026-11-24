"""TRINETRA Phase 3.2.2: Temporal Scale Invariance & Zero-Variance Tests.

Verifies:
1. Scale invariance: feature multiplication by arbitrary constants (e.g. 1e6) yields identical normalized rate and score rankings.
2. Zero-variance protection: scale_floor prevents division-by-zero when MAD == 0.
3. Outlier clipping: values beyond 10 safe scales are bounded to [-10, 10].
4. Vector update fidelity: update_and_evaluate_vector handles multi-dimensional inputs correctly.
"""

import math
import numpy as np
import pytest

from shield_rca.threat_intel.temporal_engine import RedesignedTemporalEngine


def test_scale_invariance_multiplication():
    """Verify that multiplying inputs by a constant scalar does not alter normalized rate of change or scores."""
    np.random.seed(42)
    n_train = 100
    dim = 5
    base_train = np.random.normal(loc=10.0, scale=2.0, size=(n_train, dim)).astype(np.float64)

    # Sequence of test observations with a sudden transition
    base_seq = np.random.normal(loc=10.0, scale=2.0, size=(10, dim)).astype(np.float64)
    base_seq[6:] += 20.0  # Anomaly shift

    scale_factor = 1e6
    scaled_train = base_train * scale_factor
    scaled_seq = base_seq * scale_factor

    # Engine 1: Base scale
    engine1 = RedesignedTemporalEngine(history_window_size=10, persistence_min_windows=2)
    engine1.fit_baseline_normalizer(base_train)

    # Engine 2: Multiplied scale (e.g. microseconds or bytes)
    engine2 = RedesignedTemporalEngine(history_window_size=10, persistence_min_windows=2)
    engine2.fit_baseline_normalizer(scaled_train)

    scores1 = []
    scores2 = []
    rates1 = []
    rates2 = []

    for t in range(len(base_seq)):
        ev1 = engine1.update_and_evaluate_vector(base_seq[t], timestamp=float(t))
        ev2 = engine2.update_and_evaluate_vector(scaled_seq[t], timestamp=float(t))

        scores1.append(ev1.score)
        scores2.append(ev2.score)
        rates1.append(ev1.details.get("rate_of_change", 0.0))
        rates2.append(ev2.details.get("rate_of_change", 0.0))

    # Rates of change and scores must be identical within floating point tolerance
    for r1, r2 in zip(rates1, rates2):
        assert r1 == pytest.approx(r2, rel=1e-5, abs=1e-5)

    for s1, s2 in zip(scores1, scores2):
        assert s1 == pytest.approx(s2, rel=1e-4, abs=1e-4)


def test_zero_variance_protection():
    """Verify that constant features with MAD == 0 do not cause division by zero or NaN."""
    n_train = 50
    dim = 4
    # All rows have constant value 0.0 or 100.0
    const_train = np.zeros((n_train, dim), dtype=np.float64)
    const_train[:, 1] = 100.0

    engine = RedesignedTemporalEngine()
    engine.fit_baseline_normalizer(const_train)

    assert engine.baseline_safe_scales is not None
    assert (engine.baseline_safe_scales > 0).all()
    # Floor for 0.0 is 0.10, floor for 100.0 is 5.0 (0.05 * 100)
    assert engine.baseline_safe_scales[0] == pytest.approx(0.10)
    assert engine.baseline_safe_scales[1] == pytest.approx(5.0)

    # Evaluating constant state vector must produce 0.0 without NaN
    ev = engine.update_and_evaluate_vector(const_train[0], timestamp=1.0)
    assert not math.isnan(ev.score)
    assert ev.score == pytest.approx(0.0)


def test_outlier_clipping():
    """Verify that extreme outliers are clamped to [-10, 10] in normalized space."""
    train = np.ones((50, 2), dtype=np.float64)
    engine = RedesignedTemporalEngine()
    engine.fit_baseline_normalizer(train)

    extreme_vector = np.array([1e12, -1e12], dtype=np.float64)
    norm = engine.normalize_vector(extreme_vector)

    assert norm[0] == 10.0
    assert norm[1] == -10.0
