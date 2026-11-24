"""Unit and Integration Tests for Protocol A Temporal Boundary Correction.

Tests:
1. Training-to-validation leakage prevention (zero target in val, zero input in train).
2. Validation-to-test leakage prevention.
3. Multi-horizon coverage (k=1, 3, 5).
4. Multiple sequence lengths (T=1, 2, 5, 10).
5. Multi-session boundary isolation (zero cross-session pairing).
6. Insufficient partition length handling (L < T + k).
7. Off-by-one boundary indexing verification (start + T - 1 <= pos <= end - 1 - k).
"""

from __future__ import annotations

import numpy as np
import pytest

from shield_rca.evaluation.cicids2017_partitions import CicIds2017PartitionManager
from shield_rca.network_state.future_dataset import (
    FutureStateDatasetBuilder,
    MultiHorizonFutureDataset,
)
from shield_rca.network_state.state_encoder import NetworkStateBatch
from shield_rca.network_state.state_schema import (
    STATE_FEATURE_DIM,
    STATE_SCHEMA_VERSION,
)


@pytest.fixture
def synthetic_session_batch() -> NetworkStateBatch:
    """Create a synthetic single-session NetworkStateBatch with sequential timestamps."""
    N = 100
    states = np.zeros((N, STATE_FEATURE_DIM), dtype=np.float32)
    # Put index into the first feature for unambiguous trace verification
    for i in range(N):
        states[i, 0] = float(i)
    timestamps = np.arange(1000.0, 1000.0 + N, 1.0, dtype=float)
    sources = ["session_alpha"] * N
    labels = np.zeros(N, dtype=np.int64)
    categories = ["BENIGN"] * N
    starts = timestamps - 0.5
    ends = timestamps
    feature_names = tuple(f"f_{i}" for i in range(STATE_FEATURE_DIM))

    return NetworkStateBatch(
        states=states,
        timestamps=timestamps,
        window_starts=starts,
        window_ends=ends,
        source_ids=sources,
        labels=labels,
        categories=categories,
        feature_names=feature_names,
        schema_version=STATE_SCHEMA_VERSION,
    )


@pytest.fixture
def multi_session_batch() -> NetworkStateBatch:
    """Create a synthetic multi-session NetworkStateBatch."""
    N_each = 50
    total = N_each * 2
    states = np.zeros((total, STATE_FEATURE_DIM), dtype=np.float32)
    for i in range(total):
        states[i, 0] = float(i)
    ts_alpha = np.arange(1000.0, 1000.0 + N_each, 1.0, dtype=float)
    ts_beta = np.arange(2000.0, 2000.0 + N_each, 1.0, dtype=float)
    timestamps = np.concatenate([ts_alpha, ts_beta])
    sources = ["session_alpha"] * N_each + ["session_beta"] * N_each
    starts = timestamps - 0.5
    ends = timestamps
    feature_names = tuple(f"f_{i}" for i in range(STATE_FEATURE_DIM))

    return NetworkStateBatch(
        states=states,
        timestamps=timestamps,
        window_starts=starts,
        window_ends=ends,
        source_ids=sources,
        labels=np.zeros(total, dtype=np.int64),
        categories=["BENIGN"] * total,
        feature_names=feature_names,
        schema_version=STATE_SCHEMA_VERSION,
    )


def test_partition_manager_temporal_split_metadata() -> None:
    """Verify CicIds2017PartitionManager Protocol A boundary buffer calculations."""
    pm = CicIds2017PartitionManager(random_seed=42)
    counts = {"session_alpha": 100}
    proto_a = pm.generate_protocol_a_temporal_split(
        counts,
        train_ratio=0.70,
        val_ratio=0.15,
        test_ratio=0.15,
        window_size=5,
        max_horizon=5,
        horizons=[1, 3, 5],
    )

    assert proto_a["protocol"] == "Protocol_A_Temporal_Forecasting"
    assert proto_a["window_size"] == 5
    assert proto_a["max_horizon"] == 5
    assert proto_a["buffer_size"] == 9  # (5 - 1) + 5 = 9
    assert proto_a["min_required_len"] == 10  # 5 + 5

    sb = proto_a["session_boundaries"]["session_alpha"]
    assert sb["train_range"] == (0, 70)
    assert sb["val_range"] == (70, 85)
    assert sb["test_range"] == (85, 100)

    # Check safe anchor ranges
    # Train: start=0, end=70 -> anchor in [0 + 4, 70 - 5) = [4, 65)
    assert sb["train_anchor_range"] == (4, 65)
    # Val: start=70, end=85 -> anchor in [70 + 4, 85 - 5) = [74, 80)
    assert sb["val_anchor_range"] == (74, 80)
    # Test: start=85, end=100 -> anchor in [85 + 4, 100 - 5) = [89, 95)
    assert sb["test_anchor_range"] == (89, 95)


def test_temporal_boundary_zero_leakage_all_horizons(synthetic_session_batch: NetworkStateBatch) -> None:
    """Test that no training target reaches validation, and no validation input reaches train."""
    builder = FutureStateDatasetBuilder(horizons=[1, 3, 5], sequence_length=5)
    splits = builder.build_protocol_a_datasets(
        synthetic_session_batch,
        train_ratio=0.70,
        val_ratio=0.15,
        test_ratio=0.15,
    )

    train_ds = splits["train"]
    val_ds = splits["val"]
    test_ds = splits["test"]

    # Partition intervals:
    # Train: [0, 70) -> indices 0..69
    # Val:   [70, 85) -> indices 70..84
    # Test:  [85, 100) -> indices 85..99

    for k in [1, 3, 5]:
        train_batch = train_ds.get_horizon(k)
        val_batch = val_ds.get_horizon(k)
        test_batch = test_ds.get_horizon(k)

        assert train_batch.num_pairs > 0
        assert val_batch.num_pairs > 0
        assert test_batch.num_pairs > 0

        # 1. Train inputs and targets must be strictly < 70
        train_input_indices = train_batch.current_states[:, :, 0]  # [N, T]
        train_target_indices = train_batch.target_states[:, 0]     # [N]
        assert np.all(train_input_indices < 70.0), f"Train input leaked into val for k={k}!"
        assert np.all(train_input_indices >= 0.0), f"Train input negative for k={k}!"
        assert np.all(train_target_indices < 70.0), f"Train target leaked into val for k={k}!"
        assert np.all(train_target_indices >= 0.0), f"Train target negative for k={k}!"

        # 2. Val inputs and targets must be strictly >= 70 and < 85
        val_input_indices = val_batch.current_states[:, :, 0]
        val_target_indices = val_batch.target_states[:, 0]
        assert np.all(val_input_indices >= 70.0), f"Val input leaked into train for k={k}!"
        assert np.all(val_input_indices < 85.0), f"Val input leaked into test for k={k}!"
        assert np.all(val_target_indices >= 70.0), f"Val target leaked into train for k={k}!"
        assert np.all(val_target_indices < 85.0), f"Val target leaked into test for k={k}!"

        # 3. Test inputs and targets must be strictly >= 85 and < 100
        test_input_indices = test_batch.current_states[:, :, 0]
        test_target_indices = test_batch.target_states[:, 0]
        assert np.all(test_input_indices >= 85.0), f"Test input leaked into val for k={k}!"
        assert np.all(test_input_indices < 100.0), f"Test input beyond data for k={k}!"
        assert np.all(test_target_indices >= 85.0), f"Test target leaked into val for k={k}!"
        assert np.all(test_target_indices < 100.0), f"Test target beyond data for k={k}!"

        # 4. Strict boundary gap check: Max Train Target < Min Val Input
        max_train_target = float(np.max(train_target_indices))
        min_val_input = float(np.min(val_input_indices))
        assert max_train_target < min_val_input, (
            f"Cross-split contamination! Max train target {max_train_target} >= Min val input {min_val_input}"
        )

        # 5. Strict boundary gap check: Max Val Target < Min Test Input
        max_val_target = float(np.max(val_target_indices))
        min_test_input = float(np.min(test_input_indices))
        assert max_val_target < min_test_input, (
            f"Cross-split contamination! Max val target {max_val_target} >= Min test input {min_test_input}"
        )


@pytest.mark.parametrize("T", [1, 2, 5, 10])
@pytest.mark.parametrize("k", [1, 3, 5])
def test_multiple_sequence_lengths_and_horizons(
    synthetic_session_batch: NetworkStateBatch,
    T: int,
    k: int,
) -> None:
    """Test boundary buffer across various window sizes T and prediction horizons k."""
    builder = FutureStateDatasetBuilder(horizons=[k], sequence_length=T)
    train_range = (0, 70)
    val_range = (70, 85)

    train_ds = builder.build_future_pairs(synthetic_session_batch, sequence_length=T, partition_range=train_range)
    val_ds = builder.build_future_pairs(synthetic_session_batch, sequence_length=T, partition_range=val_range)

    train_b = train_ds.get_horizon(k)
    val_b = val_ds.get_horizon(k)

    if train_b.num_pairs > 0:
        if T > 1:
            assert train_b.current_states.shape[1] == T
            assert np.all(train_b.current_states[:, :, 0] >= 0.0)
            assert np.all(train_b.current_states[:, :, 0] < 70.0)
        else:
            assert np.all(train_b.current_states[:, 0] >= 0.0)
            assert np.all(train_b.current_states[:, 0] < 70.0)
        assert np.all(train_b.target_states[:, 0] < 70.0)

    if val_b.num_pairs > 0:
        if T > 1:
            assert val_b.current_states.shape[1] == T
            assert np.all(val_b.current_states[:, :, 0] >= 70.0)
            assert np.all(val_b.current_states[:, :, 0] < 85.0)
        else:
            assert np.all(val_b.current_states[:, 0] >= 70.0)
            assert np.all(val_b.current_states[:, 0] < 85.0)
        assert np.all(val_b.target_states[:, 0] < 85.0)


def test_session_boundary_isolation(multi_session_batch: NetworkStateBatch) -> None:
    """Verify that windows and future pairs never cross different sessions."""
    builder = FutureStateDatasetBuilder(horizons=[1, 3, 5], sequence_length=5)
    ds = builder.build_future_pairs(multi_session_batch)

    for k in [1, 3, 5]:
        batch = ds.get_horizon(k)
        for i, src in enumerate(batch.source_ids):
            # Check current input
            cur_idx = batch.current_states[i, :, 0]
            targ_idx = batch.target_states[i, 0]
            if src == "session_alpha":
                assert np.all(cur_idx < 50.0), f"session_alpha input leaked into beta: {cur_idx}"
                assert targ_idx < 50.0, f"session_alpha target leaked into beta: {targ_idx}"
            else:
                assert np.all(cur_idx >= 50.0), f"session_beta input leaked into alpha: {cur_idx}"
                assert targ_idx >= 50.0, f"session_beta target leaked into alpha: {targ_idx}"


def test_insufficient_partition_length_clean_handling(synthetic_session_batch: NetworkStateBatch) -> None:
    """Verify that a partition shorter than (T + k) cleanly produces 0 pairs without crashing."""
    T = 5
    k = 5
    # Partition length = 8 < (5 + 5 = 10)
    short_range = (70, 78)
    builder = FutureStateDatasetBuilder(horizons=[k], sequence_length=T)
    ds = builder.build_future_pairs(synthetic_session_batch, partition_range=short_range)

    batch = ds.get_horizon(k)
    assert batch.num_pairs == 0
    assert ds.dropped_tail_pairs[k] == 8  # all 8 rows dropped cleanly


def test_exact_off_by_one_boundary_verification(synthetic_session_batch: NetworkStateBatch) -> None:
    """Rigorous mathematical verification of exact off-by-one endpoints."""
    # Partition [20, 40) -> len = 20
    # T = 4, k = 3
    # min required len = 4 + 3 = 7
    # anchor_start = 20 + 4 - 1 = 23
    # anchor_end = 40 - 3 = 37 (pos in range(23, 37) => pos in [23, 36])
    # Expected number of pairs = 37 - 23 = 14
    T = 4
    k = 3
    builder = FutureStateDatasetBuilder(horizons=[k], sequence_length=T)
    ds = builder.build_future_pairs(synthetic_session_batch, sequence_length=T, partition_range=(20, 40))
    batch = ds.get_horizon(k)

    assert batch.num_pairs == 14

    # First pair: anchor pos = 23
    # Input window must be [20, 21, 22, 23]
    first_input = batch.current_states[0, :, 0]
    np.testing.assert_array_equal(first_input, [20.0, 21.0, 22.0, 23.0])
    # Target must be 23 + 3 = 26
    assert batch.target_states[0, 0] == 26.0

    # Last pair: anchor pos = 36
    # Input window must be [33, 34, 35, 36]
    last_input = batch.current_states[-1, :, 0]
    np.testing.assert_array_equal(last_input, [33.0, 34.0, 35.0, 36.0])
    # Target must be 36 + 3 = 39 (which is < 40, exactly the last index in [20, 40)!)
    assert batch.target_states[-1, 0] == 39.0

    # Confirm that neither index 19 (pre-partition) nor index 40 (post-partition) is touched
    all_inputs = batch.current_states[:, :, 0].flatten()
    all_targets = batch.target_states[:, 0].flatten()
    assert np.min(all_inputs) == 20.0
    assert np.max(all_targets) == 39.0
