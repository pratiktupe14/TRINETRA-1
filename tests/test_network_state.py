"""Comprehensive tests for Network State Representation in CyberHeal AI."""

from pathlib import Path
import numpy as np
import pytest

from shield_rca.network_state.state_encoder import (
    NetworkState,
    NetworkStateBatch,
    NetworkStateEncoder,
)
from shield_rca.network_state.state_schema import (
    STATE_FEATURE_DIM,
    STATE_FEATURE_NAMES,
    STATE_SCHEMA_VERSION,
    get_state_schema_metadata,
)
from shield_rca.telemetry.dataset_builder import WindowBatch


@pytest.fixture
def mock_window() -> np.ndarray:
    """Deterministic [20, 78] window."""
    np.random.seed(42)
    return np.random.uniform(1.0, 50.0, size=(20, 78)).astype(np.float32)


@pytest.fixture
def mock_batch() -> WindowBatch:
    """Mock WindowBatch containing 5 windows of shape [5, 20, 78]."""
    np.random.seed(123)
    X = np.random.uniform(1.0, 50.0, size=(5, 20, 78)).astype(np.float32)
    y = np.array([0, 0, 1, 2, 0], dtype=np.int64)
    starts = np.array([100.0, 110.0, 120.0, 130.0, 140.0])
    ends = np.array([120.0, 130.0, 140.0, 150.0, 160.0])
    sources = ["node-1", "node-1", "node-2", "node-2", "node-3"]
    feature_names = [f"f_{i}" for i in range(78)]

    return WindowBatch(
        X=X,
        y=y,
        window_start_times=starts,
        window_end_times=ends,
        source_ids=sources,
        feature_names=feature_names,
        schema_version="1.0.0",
    )


def test_schema_metadata():
    meta = get_state_schema_metadata()
    assert meta.version == STATE_SCHEMA_VERSION
    assert meta.dimension == 280
    assert len(STATE_FEATURE_NAMES) == 280
    assert STATE_FEATURE_DIM == 280


def test_encode_single_window(mock_window):
    encoder = NetworkStateEncoder()
    state = encoder.encode_window(
        mock_window,
        timestamp=100.0,
        window_start=80.0,
        window_end=100.0,
        source_id="test-host",
    )

    assert isinstance(state, NetworkState)
    assert state.dimension == 280
    assert state.state_vector.shape == (280,)
    assert state.state_vector.dtype == np.float32
    assert np.all(np.isfinite(state.state_vector))
    assert state.timestamp == 100.0
    assert state.window_start == 80.0
    assert state.window_end == 100.0
    assert state.source_id == "test-host"
    assert state.schema_version == STATE_SCHEMA_VERSION
    assert isinstance(state.macro_metrics, dict)
    assert len(state.macro_metrics) == 10


def test_encode_batch(mock_batch):
    encoder = NetworkStateEncoder()
    batch_state = encoder.encode_batch(mock_batch)

    assert isinstance(batch_state, NetworkStateBatch)
    assert batch_state.num_states == 5
    assert batch_state.state_dim == 280
    assert batch_state.states.shape == (5, 280)
    assert batch_state.states.dtype == np.float32
    assert np.all(np.isfinite(batch_state.states))
    assert len(batch_state.timestamps) == 5
    assert len(batch_state.source_ids) == 5
    assert batch_state.schema_version == STATE_SCHEMA_VERSION


def test_batch_single_consistency(mock_batch):
    """Batch encoding must produce exact same state vectors as single window encoding."""
    encoder = NetworkStateEncoder()
    batch_state = encoder.encode_batch(mock_batch)

    for i in range(mock_batch.num_windows):
        single_state = encoder.encode_window(
            mock_batch.X[i],
            timestamp=mock_batch.window_end_times[i],
            window_start=mock_batch.window_start_times[i],
            window_end=mock_batch.window_end_times[i],
            source_id=mock_batch.source_ids[i],
        )
        assert np.allclose(batch_state.states[i], single_state.state_vector, atol=1e-6)


def test_determinism(mock_window):
    """Identical input windows must produce bit-identical states."""
    encoder = NetworkStateEncoder()
    state1 = encoder.encode_window(mock_window)
    state2 = encoder.encode_window(mock_window)

    assert np.array_equal(state1.state_vector, state2.state_vector)


def test_no_labels_in_state(mock_batch):
    """Verify ground-truth labels are strictly excluded from state vector."""
    encoder = NetworkStateEncoder()
    batch_state = encoder.encode_batch(mock_batch)

    # State vector length is exactly 280, matching STATE_FEATURE_NAMES
    assert batch_state.state_dim == len(STATE_FEATURE_NAMES)
    for name in STATE_FEATURE_NAMES:
        assert "label" not in name.lower()
        assert "attack_class" not in name.lower()


def test_no_future_leakage(mock_batch):
    """Modifying a subsequent (future) window must NOT affect the state of earlier windows."""
    encoder = NetworkStateEncoder()
    batch_state_orig = encoder.encode_batch(mock_batch)

    # Corrupt future window 4 (last window)
    corrupted_X = mock_batch.X.copy()
    corrupted_X[4] += 1000.0  # Massive change in future window

    corrupted_batch = WindowBatch(
        X=corrupted_X,
        y=mock_batch.y,
        window_start_times=mock_batch.window_start_times,
        window_end_times=mock_batch.window_end_times,
        source_ids=mock_batch.source_ids,
        feature_names=mock_batch.feature_names,
        schema_version=mock_batch.schema_version,
    )

    batch_state_corrupted = encoder.encode_batch(corrupted_batch)

    # Earlier windows 0, 1, 2, 3 must be strictly identical
    for i in range(4):
        assert np.array_equal(batch_state_orig.states[i], batch_state_corrupted.states[i])

    # Window 4 must be different
    assert not np.array_equal(batch_state_orig.states[4], batch_state_corrupted.states[4])


def test_reject_nan_and_inf():
    encoder = NetworkStateEncoder()
    bad_nan = np.zeros((10, 78), dtype=np.float32)
    bad_nan[2, 5] = np.nan
    with pytest.raises(ValueError, match="NaN or Infinite"):
        encoder.encode_window(bad_nan)

    bad_inf = np.zeros((10, 78), dtype=np.float32)
    bad_inf[2, 5] = np.inf
    with pytest.raises(ValueError, match="NaN or Infinite"):
        encoder.encode_window(bad_inf)


def test_reject_wrong_dimensions():
    encoder = NetworkStateEncoder()

    # Wrong feature dimension F=50 instead of 78
    bad_F = np.zeros((10, 50), dtype=np.float32)
    with pytest.raises(ValueError, match="dimension F must be 78"):
        encoder.encode_window(bad_F)

    # Empty window T=0
    bad_T = np.zeros((0, 78), dtype=np.float32)
    with pytest.raises(ValueError, match="length T must be >= 1"):
        encoder.encode_window(bad_T)

    # Wrong tensor ndim (3D passed to single window encoder)
    bad_3d = np.zeros((2, 10, 78), dtype=np.float32)
    with pytest.raises(ValueError, match="must be 2D"):
        encoder.encode_window(bad_3d)


def test_feature_276_syn_ack_ratio_stability():
    """Verify Feature 276 (macro_syn_ack_ratio) remains finite, stable, and bounded in [0.0, 100.0]."""
    from shield_rca.network_state.state_schema import STATE_FEATURE_NAMES
    idx_276 = STATE_FEATURE_NAMES.index("macro_syn_ack_ratio")
    assert idx_276 == 276

    from shield_rca.telemetry.feature_schema import CANONICAL_FEATURES
    syn_col = CANONICAL_FEATURES.index("syn_flag_cnt")
    ack_col = CANONICAL_FEATURES.index("ack_flag_cnt")

    encoder = NetworkStateEncoder()

    # Case 1: Both zero (syn=0, ack=0) -> 0 / (0 + 1) = 0.0
    w_zeros = np.zeros((10, 78), dtype=np.float32)
    state = encoder.encode_window(w_zeros)
    assert state.state_vector[idx_276] == 0.0
    assert state.macro_metrics["macro_syn_ack_ratio"] == 0.0

    # Case 2: Zero ACK with single SYN (syn=1, ack=0) -> 1 / (0 + 1) = 1.0
    w_single_syn = np.zeros((10, 78), dtype=np.float32)
    w_single_syn[0, syn_col] = 1.0
    state = encoder.encode_window(w_single_syn)
    assert np.isclose(state.state_vector[idx_276], 1.0)
    assert np.isclose(state.macro_metrics["macro_syn_ack_ratio"], 1.0)

    # Case 3: Zero ACK with extreme SYN probe flood (syn=10000, ack=0) -> bounded to 100.0
    w_extreme_syn = np.zeros((10, 78), dtype=np.float32)
    w_extreme_syn[:, syn_col] = 1000.0  # 10 * 1000 = 10000
    state = encoder.encode_window(w_extreme_syn)
    assert state.state_vector[idx_276] == 100.0
    assert state.macro_metrics["macro_syn_ack_ratio"] == 100.0

    # Case 4: Balanced traffic (syn=10, ack=100) -> 10 / (100 + 1) = 10/101 ~ 0.0990099
    w_balanced = np.zeros((10, 78), dtype=np.float32)
    w_balanced[:, syn_col] = 1.0   # total 10
    w_balanced[:, ack_col] = 10.0  # total 100
    state = encoder.encode_window(w_balanced)
    expected_ratio = 10.0 / 101.0
    assert np.isclose(state.state_vector[idx_276], expected_ratio, atol=1e-5)
    assert np.isclose(state.macro_metrics["macro_syn_ack_ratio"], expected_ratio, atol=1e-5)


def test_down_up_ratio_stability():
    """Verify Feature 275 (macro_down_up_ratio) remains finite, stable, and bounded in [0.0, 1000.0]."""
    from shield_rca.network_state.state_schema import STATE_FEATURE_NAMES
    idx_down_up = STATE_FEATURE_NAMES.index("macro_down_up_ratio")
    assert idx_down_up == 275

    from shield_rca.telemetry.feature_schema import CANONICAL_FEATURES
    fwd_col = CANONICAL_FEATURES.index("tot_fwd_bytes")
    bwd_col = CANONICAL_FEATURES.index("tot_bwd_bytes")

    encoder = NetworkStateEncoder()

    # Case 1: Both zero -> 0.0
    w_zeros = np.zeros((10, 78), dtype=np.float32)
    state = encoder.encode_window(w_zeros)
    assert state.state_vector[idx_down_up] == 0.0

    # Case 2: Extreme bwd bytes with 0 fwd bytes -> capped at 1000.0
    w_extreme_bwd = np.zeros((10, 78), dtype=np.float32)
    w_extreme_bwd[:, bwd_col] = 1e6
    state = encoder.encode_window(w_extreme_bwd)
    assert state.state_vector[idx_down_up] == 1000.0


def test_encode_batch_label_propagation(mock_batch):
    """Verify encode_batch automatically propagates WindowBatch.y to NetworkStateBatch.labels."""
    encoder = NetworkStateEncoder()
    batch_state = encoder.encode_batch(mock_batch)
    assert batch_state.labels is not None
    assert np.array_equal(batch_state.labels, mock_batch.y)
