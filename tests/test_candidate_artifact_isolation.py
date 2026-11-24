"""Automated Tests for Candidate Artifact Isolation and Protection Guards.

Tests:
1. Candidate paths remain strictly inside designated candidate directory.
2. Production checkpoint paths (artifacts/world_model/best_model.pt) are never selected as candidate output paths.
3. Separate candidate experiments do not overwrite each other (collision prevention).
4. Scalers are fitted exclusively on training data (never on validation or test).
5. Evaluation reuses the saved training scaler without refitting.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import torch

from shield_rca.network_state.preprocessor import NetworkStatePreprocessor
from shield_rca.network_state.state_schema import STATE_FEATURE_DIM
from shield_rca.world_model.candidate_manager import (
    CandidateArtifactManager,
    DEFAULT_CANDIDATE_ROOT,
    PRODUCTION_CHECKPOINT_PATH,
    PRODUCTION_ROOT_DIR,
    ProductionProtectionError,
    verify_candidate_path_safety,
)
from shield_rca.world_model.model import StateResidualDynamicsModel


@pytest.fixture
def temp_candidate_manager(tmp_path: Path) -> CandidateArtifactManager:
    """Create a CandidateArtifactManager in a clean temporary directory."""
    cand_root = tmp_path / "candidates" / "cic_ids2017"
    return CandidateArtifactManager(root_dir=cand_root)


@pytest.fixture
def dummy_train_states() -> np.ndarray:
    """Synthetic training states [N, 280] with known statistics."""
    rng = np.random.RandomState(42)
    return rng.normal(loc=5.0, scale=2.0, size=(100, STATE_FEATURE_DIM)).astype(np.float32)


@pytest.fixture
def dummy_val_states() -> np.ndarray:
    """Synthetic validation states [N, 280] with distinct distribution."""
    rng = np.random.RandomState(100)
    return rng.normal(loc=20.0, scale=5.0, size=(50, STATE_FEATURE_DIM)).astype(np.float32)


def test_candidate_paths_stay_inside_designated_root(temp_candidate_manager: CandidateArtifactManager) -> None:
    """Verify that all created experiment paths remain strictly inside the candidate root."""
    exp_dir = temp_candidate_manager.create_experiment(
        experiment_name="test_gru_run1",
        model_type="GRUDynamicsWorldModel",
        config={"hidden_dim": 128},
        seed=42,
    )

    # Must be inside root
    assert exp_dir.resolve().is_relative_to(temp_candidate_manager.root_dir.resolve())
    assert (exp_dir / "experiment_manifest.json").exists()
    assert (exp_dir / "model_config.json").exists()
    assert (exp_dir / "training.log").exists()


def test_production_checkpoint_path_is_strictly_protected() -> None:
    """Verify that targeting the production checkpoint or root raises ProductionProtectionError."""
    # 1. Direct file attempt
    with pytest.raises(ProductionProtectionError, match="Attempted to target production checkpoint"):
        verify_candidate_path_safety(PRODUCTION_CHECKPOINT_PATH)

    # 2. Production root attempt
    with pytest.raises(ProductionProtectionError, match="Attempted to target production root directory"):
        verify_candidate_path_safety(PRODUCTION_ROOT_DIR)

    # 3. Direct attempt via manager
    with pytest.raises(ProductionProtectionError):
        CandidateArtifactManager(root_dir=PRODUCTION_ROOT_DIR)


def test_separate_experiments_do_not_overwrite(temp_candidate_manager: CandidateArtifactManager) -> None:
    """Verify that creating experiments with identical names auto-increments to prevent collisions."""
    exp1 = temp_candidate_manager.create_experiment(
        experiment_name="exp_collision_test",
        model_type="GRUDynamicsWorldModel",
        config={"run": 1},
        allow_collision=False,
    )

    exp2 = temp_candidate_manager.create_experiment(
        experiment_name="exp_collision_test",
        model_type="GRUDynamicsWorldModel",
        config={"run": 2},
        allow_collision=False,
    )

    # Must be two distinct directories
    assert exp1 != exp2
    assert exp1.name == "exp_collision_test"
    assert exp2.name == "exp_collision_test_v2"
    assert exp1.exists()
    assert exp2.exists()

    with open(exp1 / "model_config.json") as f:
        c1 = json.load(f)
    with open(exp2 / "model_config.json") as f:
        c2 = json.load(f)

    assert c1["run"] == 1
    assert c2["run"] == 2


def test_scaler_fitted_exclusively_on_train_data(
    temp_candidate_manager: CandidateArtifactManager,
    dummy_train_states: np.ndarray,
    dummy_val_states: np.ndarray,
) -> None:
    """Verify that scaler parameters reflect ONLY training data statistics."""
    exp_dir = temp_candidate_manager.create_experiment(
        experiment_name="scaler_test_run",
        model_type="StateResidualDynamicsModel",
        config={},
    )

    # Fit exclusively on train data
    train_preprocessor = temp_candidate_manager.fit_and_save_training_scaler(
        experiment_dir=exp_dir,
        train_states=dummy_train_states,
        scaler_type="standard",
    )

    assert train_preprocessor.is_fitted
    # Scaler mean must match dummy_train_states mean (close to 5.0)
    scaler_mean = train_preprocessor.scaler.mean_
    expected_train_mean = np.mean(dummy_train_states, axis=0)
    np.testing.assert_allclose(scaler_mean, expected_train_mean, rtol=1e-5)

    # Crucial check: Scaler mean must NOT match dummy_val_states mean (around 20.0)
    val_mean = np.mean(dummy_val_states, axis=0)
    assert not np.allclose(scaler_mean, val_mean, atol=1.0), "Validation data contaminated scaler!"

    # Verify files saved
    assert (exp_dir / "state_scaler.joblib").exists()
    assert (exp_dir / "state_preprocessor_meta.json").exists()


def test_evaluation_reuses_saved_scaler_without_refitting(
    temp_candidate_manager: CandidateArtifactManager,
    dummy_train_states: np.ndarray,
    dummy_val_states: np.ndarray,
) -> None:
    """Verify that evaluation scaler is reloaded from disk and normalizes without altering parameters."""
    exp_dir = temp_candidate_manager.create_experiment(
        experiment_name="eval_scaler_reuse",
        model_type="StateResidualDynamicsModel",
        config={},
    )

    # 1. Fit and save
    fitted_preprocessor = temp_candidate_manager.fit_and_save_training_scaler(
        experiment_dir=exp_dir,
        train_states=dummy_train_states,
        scaler_type="standard",
    )
    initial_mean = fitted_preprocessor.scaler.mean_.copy()
    initial_var = fitted_preprocessor.scaler.var_.copy()

    # 2. Reload for evaluation
    eval_preprocessor = temp_candidate_manager.load_evaluation_scaler(exp_dir)
    assert eval_preprocessor.is_fitted
    np.testing.assert_array_equal(eval_preprocessor.scaler.mean_, initial_mean)
    np.testing.assert_array_equal(eval_preprocessor.scaler.var_, initial_var)

    # 3. Transform validation data
    val_scaled = eval_preprocessor.transform(dummy_val_states)
    assert val_scaled.shape == dummy_val_states.shape

    # 4. Verify scaler parameters were NOT updated during evaluation
    np.testing.assert_array_equal(eval_preprocessor.scaler.mean_, initial_mean)
    np.testing.assert_array_equal(eval_preprocessor.scaler.var_, initial_var)


def test_candidate_model_save_and_load(temp_candidate_manager: CandidateArtifactManager) -> None:
    """Verify candidate model saving, manifest update, and reloading."""
    exp_dir = temp_candidate_manager.create_experiment(
        experiment_name="cand_model_lifecycle",
        model_type="StateResidualDynamicsModel",
        config={"hidden_dim": 64, "num_blocks": 1, "max_horizon": 5},
    )

    model = StateResidualDynamicsModel(
        state_dim=STATE_FEATURE_DIM,
        hidden_dim=64,
        num_blocks=1,
        max_horizon=5,
    )

    metrics = {"train_loss": 0.05, "val_loss": 0.08}
    weights_path = temp_candidate_manager.save_candidate_model(
        exp_dir,
        model=model,
        config={"hidden_dim": 64, "num_blocks": 1, "max_horizon": 5},
        metrics=metrics,
    )

    assert weights_path.exists()
    assert weights_path.name == "candidate_model.pt"

    # Reload
    loaded_model, loaded_config, loaded_manifest = temp_candidate_manager.load_candidate_model(exp_dir)
    assert loaded_config["hidden_dim"] == 64
    assert loaded_manifest["status"] == "TRAINED"
    assert loaded_manifest["training_summary_metrics"]["val_loss"] == 0.08

    # Weights match
    for p1, p2 in zip(model.parameters(), loaded_model.parameters()):
        torch.testing.assert_close(p1, p2)
