"""Unit and Integration Tests for Phase 2 Candidate World Model Pipeline."""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pytest
import torch

from shield_rca.network_state.future_dataset import (
    FutureStateDatasetBuilder,
    MultiHorizonFutureDataset,
    NetworkStateBatch,
)
from shield_rca.network_state.state_schema import STATE_FEATURE_DIM, STATE_SCHEMA_VERSION
from shield_rca.world_model.candidate_manager import (
    CandidateArtifactManager,
    ProductionProtectionError,
    PRODUCTION_CHECKPOINT_PATH,
)
from shield_rca.world_model.candidates import (
    GRUDynamicsWorldModel,
    GRUAttentionDynamicsWorldModel,
    TemporalContextResidualModel,
)
from shield_rca.world_model.cicids2017_candidate_pipeline import (
    EXPECTED_PRODUCTION_SHA256,
    assert_production_checkpoint_preserved,
    compute_production_checkpoint_hash,
    evaluate_candidate_model,
    evaluate_mean_state_baseline,
    evaluate_persistence_baseline,
)


def _make_synthetic_batch(n_windows: int = 40) -> NetworkStateBatch:
    """Create a synthetic NetworkStateBatch for testing."""
    rng = np.random.default_rng(42)
    states = rng.standard_normal((n_windows, STATE_FEATURE_DIM)).astype(np.float32)
    timestamps = np.arange(n_windows, dtype=np.float64) * 10.0
    starts = timestamps.copy()
    ends = timestamps + 10.0
    sources = ["session_1"] * n_windows
    labels = np.zeros(n_windows, dtype=np.int64)

    return NetworkStateBatch(
        states=states,
        timestamps=timestamps,
        window_starts=starts,
        window_ends=ends,
        source_ids=sources,
        labels=labels,
        feature_names=[f"f_{i}" for i in range(STATE_FEATURE_DIM)],
        schema_version=STATE_SCHEMA_VERSION,
    )


def test_production_checkpoint_hash_invariant():
    """Verify production checkpoint matches expected SHA-256."""
    h = compute_production_checkpoint_hash()
    assert h == EXPECTED_PRODUCTION_SHA256
    assert_production_checkpoint_preserved()


def test_candidate_manager_lifecycle(tmp_path: Path):
    """Test candidate experiment creation, saving, and loading for all 3 architectures."""
    manager = CandidateArtifactManager(root_dir=tmp_path)

    # 1. Candidate A: GRU
    exp_dir_gru = manager.create_experiment(
        experiment_name="test_gru",
        model_type="GRUDynamicsWorldModel",
        config={"state_dim": 280, "hidden_dim": 64, "num_layers": 1},
    )
    gru_model = GRUDynamicsWorldModel(state_dim=280, hidden_dim=64, num_layers=1)
    manager.save_candidate_model(exp_dir_gru, gru_model, config={"state_dim": 280, "hidden_dim": 64})
    loaded_gru, cfg_gru, _ = manager.load_candidate_model(exp_dir_gru)
    assert isinstance(loaded_gru, GRUDynamicsWorldModel)

    # 2. Candidate B: GRU+Attention
    exp_dir_attn = manager.create_experiment(
        experiment_name="test_gru_attn",
        model_type="GRUAttentionDynamicsWorldModel",
        config={"state_dim": 280, "hidden_dim": 64, "num_layers": 1},
    )
    attn_model = GRUAttentionDynamicsWorldModel(state_dim=280, hidden_dim=64, num_layers=1)
    manager.save_candidate_model(exp_dir_attn, attn_model, config={"state_dim": 280, "hidden_dim": 64})
    loaded_attn, cfg_attn, _ = manager.load_candidate_model(exp_dir_attn)
    assert isinstance(loaded_attn, GRUAttentionDynamicsWorldModel)

    # 3. Candidate C: Temporal Residual
    exp_dir_res = manager.create_experiment(
        experiment_name="test_temp_res",
        model_type="TemporalContextResidualModel",
        config={"state_dim": 280, "hidden_dim": 64, "num_blocks": 1},
    )
    res_model = TemporalContextResidualModel(state_dim=280, hidden_dim=64, num_blocks=1)
    manager.save_candidate_model(exp_dir_res, res_model, config={"state_dim": 280, "hidden_dim": 64})
    loaded_res, cfg_res, _ = manager.load_candidate_model(exp_dir_res)
    assert isinstance(loaded_res, TemporalContextResidualModel)


def test_baseline_evaluations():
    """Verify persistence and mean-state baselines evaluate correctly without NaNs."""
    batch = _make_synthetic_batch(n_windows=100)
    builder = FutureStateDatasetBuilder(horizons=[1, 3], sequence_length=5)
    splits = builder.build_protocol_a_datasets(batch, train_ratio=0.6, val_ratio=0.2, test_ratio=0.2)

    train_ds = splits["train"]
    test_ds = splits["test"]

    # Evaluate persistence baseline
    pers_res = evaluate_persistence_baseline(test_ds, horizons=[1, 3])
    assert "overall" in pers_res
    assert "mae" in pers_res["overall"]
    assert not np.isnan(pers_res["overall"]["mae"])
    assert "k_1" in pers_res["per_horizon"]
    assert "k_3" in pers_res["per_horizon"]

    # Evaluate mean-state baseline
    mean_res = evaluate_mean_state_baseline(train_ds, test_ds, horizons=[1, 3])
    assert "overall" in mean_res
    assert "mae" in mean_res["overall"]
    assert not np.isnan(mean_res["overall"]["mae"])
    assert "k_1" in mean_res["per_horizon"]


def test_candidate_model_evaluation():
    """Verify evaluate_candidate_model executes forward pass on test dataset."""
    batch = _make_synthetic_batch(n_windows=100)
    builder = FutureStateDatasetBuilder(horizons=[1, 3], sequence_length=5)
    splits = builder.build_protocol_a_datasets(batch, train_ratio=0.6, val_ratio=0.2, test_ratio=0.2)

    test_ds = splits["test"]
    model = GRUDynamicsWorldModel(state_dim=280, hidden_dim=64, num_layers=1)

    eval_res = evaluate_candidate_model(model, test_ds, horizons=[1, 3])
    assert "overall" in eval_res
    assert "loss" in eval_res["overall"]
    assert "mae" in eval_res["overall"]
    assert eval_res["overall"]["loss"] >= 0.0
