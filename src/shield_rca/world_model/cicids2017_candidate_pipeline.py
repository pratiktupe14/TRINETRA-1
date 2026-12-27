"""CIC-IDS2017 Real-Data Candidate World Model Training & Evaluation Pipeline.

Orchestrates Phase 2 real-data candidate World Model training and benchmarking:
1. Ingests authentic CIC-IDS2017 flows from archive.zip across representative sessions.
2. Encodes 78 canonical flow features into 280-dimensional Network State vectors.
3. Constructs Protocol A chronological splits with boundary buffer exclusion.
4. Fits NetworkStatePreprocessor EXCLUSIVELY on training states.
5. Trains three distinct candidate architectures:
   - Candidate A: GRUDynamicsWorldModel (Recurrent GRU Dynamics)
   - Candidate B: GRUAttentionDynamicsWorldModel (GRU + Temporal Self-Attention)
   - Candidate C: TemporalContextResidualModel (Group-Gated Multi-Scale Residual Dynamics)
6. Evaluates on the identical holdout test split against:
   - Persistence Baseline (S_{t+k} = S_t)
   - Mean-State Baseline (S_{t+k} = mu_train)
   - Frozen Production World Model (artifacts/world_model/best_model.pt)
7. Evaluates Protocol C Unseen Attack Generalization on held-out Infiltration and Bot traffic.
8. Enforces strict candidate isolation via CandidateArtifactManager under:
   artifacts/world_model/candidates/cic_ids2017/
9. Strictly asserts production checkpoint SHA-256 invariant before and after.
"""

from __future__ import annotations

import collections
import hashlib
import json
import logging
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch
import torch.nn as nn

from ..evaluation.cicids2017_adapter import CicIds2017Adapter
from ..network_state.future_dataset import (
    FutureStateDatasetBuilder,
    FutureStatePairBatch,
    MultiHorizonFutureDataset,
)
from ..network_state.preprocessor import NetworkStatePreprocessor
from ..network_state.state_encoder import NetworkStateBatch, NetworkStateEncoder
from ..network_state.state_schema import STATE_FEATURE_DIM, STATE_SCHEMA_VERSION
from ..telemetry.dataset_builder import DatasetBuilder
from .baselines import PersistenceBaseline
from .candidate_manager import (
    CandidateArtifactManager,
    DEFAULT_CANDIDATE_ROOT,
    PRODUCTION_CHECKPOINT_PATH,
    verify_candidate_path_safety,
)
from .candidates import (
    GRUAttentionDynamicsWorldModel,
    GRUDynamicsWorldModel,
    TemporalContextResidualModel,
)
from .checkpoint import load_world_model_checkpoint
from .loss import WorldModelLoss
from .model import StateResidualDynamicsModel
from .trainer import WorldModelTrainer

logger = logging.getLogger(__name__)

EXPECTED_PRODUCTION_SHA256 = (
    "78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4"
)

# Standard evaluation denominator epsilon to prevent zero-division spikes on sparse features
EPS_DENOM = 1.0


def compute_production_checkpoint_hash() -> str:
    """Compute and return the lowercase SHA-256 hash of artifacts/world_model/best_model.pt."""
    if not PRODUCTION_CHECKPOINT_PATH.exists():
        raise FileNotFoundError(f"Production checkpoint missing at {PRODUCTION_CHECKPOINT_PATH}")
    h = hashlib.sha256()
    with open(PRODUCTION_CHECKPOINT_PATH, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def assert_production_checkpoint_preserved(expected_hash: str = EXPECTED_PRODUCTION_SHA256) -> None:
    """Assert that the production checkpoint has not been modified."""
    current_hash = compute_production_checkpoint_hash()
    if current_hash != expected_hash:
        raise RuntimeError(
            f"SECURITY BREACH: Production checkpoint SHA-256 altered!\n"
            f"Expected: {expected_hash}\n"
            f"Actual:   {current_hash}"
        )


@dataclass(slots=True)
class IngestedTemporalData:
    """Container for preprocessed and partitioned temporal datasets."""

    train_ds: MultiHorizonFutureDataset
    val_ds: MultiHorizonFutureDataset
    test_ds: MultiHorizonFutureDataset
    preprocessor: NetworkStatePreprocessor
    horizons: list[int]
    sequence_length: int
    train_count: int
    val_count: int
    test_count: int
    session_counts: dict[str, int]
    total_raw_flows: int


def load_and_prepare_cicids2017_data(
    archive_path: Path | str | None = None,
    training_sessions: list[str] | None = None,
    max_flows_per_session: int = 10000,
    window_size: int = 20,
    window_stride: int = 10,
    sequence_length: int = 5,
    horizons: list[int] | None = None,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    experiment_dir: Path | str | None = None,
) -> IngestedTemporalData:
    """Ingest real CIC-IDS2017 flows, encode to 280-D states, and partition with boundary buffers.

    Guarantees:
    - Zero future target leakage across partitions.
    - Zero cross-session window pairing.
    - Normalization scaler fitted EXCLUSIVELY on training split.
    """
    from ..config_paths import get_cicids2017_archive_path

    resolved_archive = Path(archive_path) if archive_path is not None else get_cicids2017_archive_path()
    configured_horizons = sorted(horizons) if horizons is not None else [1, 3, 5]
    sessions = training_sessions or [
        "Monday-WorkingHours",
        "Tuesday-WorkingHours",
        "Wednesday-workingHours",
        "Friday-WorkingHours-Afternoon-DDos",
        "Friday-WorkingHours-Afternoon-PortScan",
    ]

    adapter = CicIds2017Adapter()
    dataset_builder = DatasetBuilder(window_size=window_size, stride=window_stride)
    encoder = NetworkStateEncoder()

    all_state_batches: list[NetworkStateBatch] = []
    session_flow_counts: dict[str, int] = {}
    total_flows = 0

    logger.info("Ingesting CIC-IDS2017 data across %d sessions...", len(sessions))
    for session_name in sessions:
        stream = adapter.stream_zip_archive(
            archive_path=resolved_archive,
            chunksize=5000,
            max_rows_per_file=max_flows_per_session,
            session_filter=[session_name],
        )

        chunks = list(stream)
        if not chunks:
            logger.warning("No flows streamed for session: %s", session_name)
            continue

        feat_df = pd.concat([c[1] for c in chunks], ignore_index=True)
        meta_df = pd.concat([c[2] for c in chunks], ignore_index=True)
        n_flows = len(feat_df)
        session_flow_counts[session_name] = n_flows
        total_flows += n_flows

        combined_df = feat_df.copy()
        combined_df["scenario_id"] = session_name
        combined_df["flow_start_time"] = np.arange(n_flows, dtype=float)
        combined_df["label_int"] = meta_df["binary_label"].values

        # 1. Flow windowing
        w_batch = dataset_builder.build_windows(combined_df)

        # 2. State encoding (78 -> 280)
        s_batch = encoder.encode_batch(w_batch)
        all_state_batches.append(s_batch)

    if not all_state_batches:
        raise ValueError("Zero states could be encoded from the selected sessions")

    # Combine all session states into a single unified batch
    combined_states = np.vstack([sb.states for sb in all_state_batches])
    combined_timestamps = np.concatenate([sb.timestamps for sb in all_state_batches])
    combined_starts = np.concatenate([sb.window_starts for sb in all_state_batches])
    combined_ends = np.concatenate([sb.window_ends for sb in all_state_batches])
    combined_sources: list[str] = []
    for sb in all_state_batches:
        combined_sources.extend(sb.source_ids)
    combined_labels = (
        np.concatenate([sb.labels for sb in all_state_batches])
        if all_state_batches[0].labels is not None
        else None
    )
    combined_cats: list[str] | None = None
    if all_state_batches[0].categories is not None:
        combined_cats = []
        for sb in all_state_batches:
            if sb.categories:
                combined_cats.extend(sb.categories)

    unified_batch = NetworkStateBatch(
        states=combined_states,
        timestamps=combined_timestamps,
        window_starts=combined_starts,
        window_ends=combined_ends,
        source_ids=combined_sources,
        labels=combined_labels,
        categories=combined_cats,
        feature_names=all_state_batches[0].feature_names,
        schema_version=STATE_SCHEMA_VERSION,
    )

    # 3. Protocol A Partitioning with Boundary Buffer
    future_builder = FutureStateDatasetBuilder(
        horizons=configured_horizons, sequence_length=sequence_length
    )
    raw_splits = future_builder.build_protocol_a_datasets(
        unified_batch,
        train_ratio=train_ratio,
        val_ratio=val_ratio,
        test_ratio=test_ratio,
        sequence_length=sequence_length,
    )

    # 4. Extract training states to fit normalization scaler strictly on training split
    train_k1 = raw_splits["train"].get_horizon(configured_horizons[0])
    # Extract all unscaled states from training inputs
    train_raw_states = (
        train_k1.current_states[:, -1, :]
        if train_k1.current_states.ndim == 3
        else train_k1.current_states
    )

    # Fit scaler strictly on training data
    preprocessor = NetworkStatePreprocessor(scaler_type="standard", use_log1p=False)
    preprocessor.fit(train_raw_states)

    if experiment_dir is not None:
        preprocessor.save(experiment_dir)

    # 5. Transform all splits using training-fitted scaler
    def _normalize_future_dataset(ds: MultiHorizonFutureDataset) -> MultiHorizonFutureDataset:
        norm_batches: dict[int, FutureStatePairBatch] = {}
        for k in configured_horizons:
            b = ds.get_horizon(k)
            if b.num_pairs == 0:
                norm_batches[k] = b
                continue

            curr_norm = preprocessor.transform(b.current_states)
            targ_norm = preprocessor.transform(b.target_states)

            norm_batches[k] = FutureStatePairBatch(
                current_states=curr_norm,
                target_states=targ_norm,
                current_timestamps=b.current_timestamps,
                target_timestamps=b.target_timestamps,
                delta_times=b.delta_times,
                horizon=k,
                source_ids=b.source_ids,
                schema_version=b.schema_version,
                current_labels=b.current_labels,
                target_labels=b.target_labels,
                current_categories=b.current_categories,
                target_categories=b.target_categories,
            )

        return MultiHorizonFutureDataset(
            batches=norm_batches,
            horizons=configured_horizons,
            total_states_input=ds.total_states_input,
            dropped_tail_pairs=ds.dropped_tail_pairs,
            schema_version=ds.schema_version,
        )

    norm_train_ds = _normalize_future_dataset(raw_splits["train"])
    norm_val_ds = _normalize_future_dataset(raw_splits["val"])
    norm_test_ds = _normalize_future_dataset(raw_splits["test"])

    return IngestedTemporalData(
        train_ds=norm_train_ds,
        val_ds=norm_val_ds,
        test_ds=norm_test_ds,
        preprocessor=preprocessor,
        horizons=configured_horizons,
        sequence_length=sequence_length,
        train_count=norm_train_ds.total_usable_pairs,
        val_count=norm_val_ds.total_usable_pairs,
        test_count=norm_test_ds.total_usable_pairs,
        session_counts=session_flow_counts,
        total_raw_flows=total_flows,
    )


def train_single_candidate(
    candidate_key: str,
    data: IngestedTemporalData,
    manager: CandidateArtifactManager,
    max_epochs: int = 12,
    batch_size: int = 32,
    learning_rate: float = 1e-3,
    patience: int = 4,
    seed: int = 42,
) -> dict[str, Any]:
    """Train an individual candidate architecture with full isolation and manifest tracking."""
    assert_production_checkpoint_preserved()

    # Model configuration mappings
    if candidate_key == "gru":
        exp_name = "gru_cicids2017"
        model_type = "GRUDynamicsWorldModel"
        config = {
            "model_type": model_type,
            "state_dim": STATE_FEATURE_DIM,
            "hidden_dim": 128,
            "num_layers": 2,
            "num_blocks": 2,
            "dropout": 0.05,
            "max_horizon": 16,
            "horizons": data.horizons,
            "sequence_length": data.sequence_length,
            "learning_rate": learning_rate,
            "batch_size": batch_size,
            "max_epochs": max_epochs,
            "seed": seed,
        }
        model = GRUDynamicsWorldModel(
            state_dim=STATE_FEATURE_DIM,
            hidden_dim=128,
            num_layers=2,
            dropout=0.05,
            max_horizon=16,
            bidirectional=False,
            require_temporal_sequence=True,
        )
    elif candidate_key == "gru_attention":
        exp_name = "gru_attention_cicids2017"
        model_type = "GRUAttentionDynamicsWorldModel"
        config = {
            "model_type": model_type,
            "state_dim": STATE_FEATURE_DIM,
            "hidden_dim": 128,
            "num_layers": 2,
            "num_blocks": 2,
            "dropout": 0.05,
            "max_horizon": 16,
            "horizons": data.horizons,
            "sequence_length": data.sequence_length,
            "learning_rate": learning_rate,
            "batch_size": batch_size,
            "max_epochs": max_epochs,
            "seed": seed,
        }
        model = GRUAttentionDynamicsWorldModel(
            state_dim=STATE_FEATURE_DIM,
            hidden_dim=128,
            num_layers=2,
            dropout=0.05,
            max_horizon=16,
        )
    elif candidate_key == "temporal_residual":
        exp_name = "temporal_residual_cicids2017"
        model_type = "TemporalContextResidualModel"
        config = {
            "model_type": model_type,
            "state_dim": STATE_FEATURE_DIM,
            "hidden_dim": 128,
            "num_blocks": 2,
            "dropout": 0.05,
            "max_horizon": 16,
            "horizons": data.horizons,
            "sequence_length": data.sequence_length,
            "learning_rate": learning_rate,
            "batch_size": batch_size,
            "max_epochs": max_epochs,
            "seed": seed,
        }
        model = TemporalContextResidualModel(
            state_dim=STATE_FEATURE_DIM,
            hidden_dim=128,
            num_blocks=2,
            dropout=0.05,
            max_horizon=16,
        )
    else:
        raise ValueError(f"Unknown candidate key: {candidate_key}")

    # Create isolated experiment directory
    exp_dir = manager.create_experiment(
        experiment_name=exp_name,
        model_type=model_type,
        config=config,
        seed=seed,
        dataset_refs={"sessions": data.session_counts, "total_raw_flows": data.total_raw_flows},
        partition_refs={"train_pairs": data.train_count, "val_pairs": data.val_count},
    )

    # Save fitted training scaler in experiment dir
    data.preprocessor.save(exp_dir)

    # Train with early stopping
    trainer = WorldModelTrainer(
        model=model,
        learning_rate=learning_rate,
        weight_decay=1e-4,
        batch_size=batch_size,
        max_epochs=max_epochs,
        patience=patience,
        delta_huber=1.0,
        seed=seed,
    )

    logger.info("Training candidate '%s' on %d pairs...", exp_name, data.train_count)
    t0 = time.time()
    history = trainer.fit(data.train_ds, data.val_ds)
    train_duration = time.time() - t0

    # Save best checkpoint
    manager.save_candidate_model(
        experiment_dir=exp_dir,
        model=model,
        config=config,
        metrics={
            "best_val_loss": trainer.best_val_loss,
            "epochs_completed": len(trainer.history),
            "train_duration_seconds": train_duration,
        },
    )

    # Record training history log
    manager.save_metrics(exp_dir, "training_history", {"history": history, "duration": train_duration})

    assert_production_checkpoint_preserved()
    return {
        "candidate_key": candidate_key,
        "experiment_dir": exp_dir,
        "model": model,
        "config": config,
        "history": history,
        "best_val_loss": trainer.best_val_loss,
        "epochs": len(trainer.history),
        "duration_seconds": train_duration,
    }


def evaluate_candidate_model(
    model: nn.Module,
    test_ds: MultiHorizonFutureDataset,
    horizons: list[int] | None = None,
) -> dict[str, Any]:
    """Evaluate model on holdout test set with detailed metrics across all horizons."""
    configured_horizons = sorted(horizons) if horizons is not None else [1, 3, 5]
    loss_fn = WorldModelLoss(delta=1.0)
    model.eval()

    horizon_results: dict[str, dict[str, float]] = {}
    all_diffs: list[np.ndarray] = []
    all_rel_errors: list[np.ndarray] = []
    all_losses: list[float] = []

    with torch.no_grad():
        for k in configured_horizons:
            b = test_ds.get_horizon(k)
            if b.num_pairs == 0:
                continue

            x = torch.from_numpy(b.current_states).float()
            y = torch.from_numpy(b.target_states).float()
            k_tensor = torch.full((b.num_pairs,), k, dtype=torch.long)
            dt_tensor = torch.from_numpy(b.delta_times).float()

            pred = model(x, k_tensor, dt_tensor)
            huber_loss = float(loss_fn(pred, y).item())

            pred_np = pred.cpu().numpy()
            y_np = y.cpu().numpy()

            diff = np.abs(pred_np - y_np)
            sq_diff = (pred_np - y_np) ** 2
            # Safe denominator for relative error: max(|y|, EPS_DENOM)
            denom = np.maximum(np.abs(y_np), EPS_DENOM)
            rel_err = diff / denom

            mae = float(np.mean(diff))
            mse = float(np.mean(sq_diff))
            rmse = float(np.sqrt(mse))
            mre = float(np.mean(rel_err))

            horizon_results[f"k_{k}"] = {
                "loss": huber_loss,
                "mae": mae,
                "mse": mse,
                "rmse": rmse,
                "mre": mre,
                "num_pairs": b.num_pairs,
            }

            all_diffs.append(diff)
            all_rel_errors.append(rel_err)
            all_losses.append(huber_loss)

    cat_diffs = np.vstack(all_diffs) if all_diffs else np.zeros((1, STATE_FEATURE_DIM))
    cat_rel = np.vstack(all_rel_errors) if all_rel_errors else np.zeros((1, STATE_FEATURE_DIM))

    overall_mae = float(np.mean(cat_diffs))
    overall_mse = float(np.mean(cat_diffs ** 2))
    overall_rmse = float(np.sqrt(overall_mse))
    overall_mre = float(np.mean(cat_rel))
    overall_loss = float(np.mean(all_losses)) if all_losses else 0.0

    return {
        "overall": {
            "loss": overall_loss,
            "mae": overall_mae,
            "mse": overall_mse,
            "rmse": overall_rmse,
            "mre": overall_mre,
        },
        "per_horizon": horizon_results,
    }


def evaluate_persistence_baseline(
    test_ds: MultiHorizonFutureDataset,
    horizons: list[int] | None = None,
) -> dict[str, Any]:
    """Evaluate Persistence Baseline (S_{t+k} = S_t) on holdout test set."""
    configured_horizons = sorted(horizons) if horizons is not None else [1, 3, 5]
    pers = PersistenceBaseline()

    horizon_results: dict[str, dict[str, float]] = {}
    all_diffs: list[np.ndarray] = []
    all_rel_errors: list[np.ndarray] = []

    for k in configured_horizons:
        b = test_ds.get_horizon(k)
        if b.num_pairs == 0:
            continue

        pred_np = pers.predict(b.current_states)
        y_np = b.target_states

        diff = np.abs(pred_np - y_np)
        sq_diff = (pred_np - y_np) ** 2
        denom = np.maximum(np.abs(y_np), EPS_DENOM)
        rel_err = diff / denom

        mae = float(np.mean(diff))
        mse = float(np.mean(sq_diff))
        rmse = float(np.sqrt(mse))
        mre = float(np.mean(rel_err))

        horizon_results[f"k_{k}"] = {
            "mae": mae,
            "mse": mse,
            "rmse": rmse,
            "mre": mre,
            "num_pairs": b.num_pairs,
        }

        all_diffs.append(diff)
        all_rel_errors.append(rel_err)

    cat_diffs = np.vstack(all_diffs) if all_diffs else np.zeros((1, STATE_FEATURE_DIM))
    cat_rel = np.vstack(all_rel_errors) if all_rel_errors else np.zeros((1, STATE_FEATURE_DIM))

    return {
        "overall": {
            "mae": float(np.mean(cat_diffs)),
            "mse": float(np.mean(cat_diffs ** 2)),
            "rmse": float(np.sqrt(np.mean(cat_diffs ** 2))),
            "mre": float(np.mean(cat_rel)),
        },
        "per_horizon": horizon_results,
    }


def evaluate_mean_state_baseline(
    train_ds: MultiHorizonFutureDataset,
    test_ds: MultiHorizonFutureDataset,
    horizons: list[int] | None = None,
) -> dict[str, Any]:
    """Evaluate Mean-State Baseline (S_{t+k} = mu_train) on holdout test set."""
    configured_horizons = sorted(horizons) if horizons is not None else [1, 3, 5]

    # Compute centroid strictly from training targets
    train_targets: list[np.ndarray] = []
    for k in configured_horizons:
        b = train_ds.get_horizon(k)
        if b.num_pairs > 0:
            train_targets.append(b.target_states)
    centroid = np.mean(np.vstack(train_targets), axis=0) if train_targets else np.zeros(STATE_FEATURE_DIM)

    horizon_results: dict[str, dict[str, float]] = {}
    all_diffs: list[np.ndarray] = []
    all_rel_errors: list[np.ndarray] = []

    for k in configured_horizons:
        b = test_ds.get_horizon(k)
        if b.num_pairs == 0:
            continue

        pred_np = np.tile(centroid, (b.num_pairs, 1))
        y_np = b.target_states

        diff = np.abs(pred_np - y_np)
        sq_diff = (pred_np - y_np) ** 2
        denom = np.maximum(np.abs(y_np), EPS_DENOM)
        rel_err = diff / denom

        mae = float(np.mean(diff))
        mse = float(np.mean(sq_diff))
        rmse = float(np.sqrt(mse))
        mre = float(np.mean(rel_err))

        horizon_results[f"k_{k}"] = {
            "mae": mae,
            "mse": mse,
            "rmse": rmse,
            "mre": mre,
            "num_pairs": b.num_pairs,
        }

        all_diffs.append(diff)
        all_rel_errors.append(rel_err)

    cat_diffs = np.vstack(all_diffs) if all_diffs else np.zeros((1, STATE_FEATURE_DIM))
    cat_rel = np.vstack(all_rel_errors) if all_rel_errors else np.zeros((1, STATE_FEATURE_DIM))

    return {
        "overall": {
            "mae": float(np.mean(cat_diffs)),
            "mse": float(np.mean(cat_diffs ** 2)),
            "rmse": float(np.sqrt(np.mean(cat_diffs ** 2))),
            "mre": float(np.mean(cat_rel)),
        },
        "per_horizon": horizon_results,
    }


def evaluate_protocol_c_unseen_anomaly(
    model: nn.Module,
    preprocessor: NetworkStatePreprocessor,
    archive_path: Path | str | None = None,
    max_flows_per_session: int = 5000,
) -> dict[str, Any]:
    """Evaluate Protocol C unseen attack-family holdout (Infiltration & Bot).

    Measures prediction residual divergence E = || S_{t+k} - S_hat_{t+k} ||_2^2
    on held-out attack traffic compared against benign reference traffic.
    """
    from ..config_paths import get_cicids2017_archive_path

    resolved_archive = Path(archive_path) if archive_path is not None else get_cicids2017_archive_path()
    model.eval()
    unseen_sessions = [
        "Thursday-WorkingHours-Afternoon-Infilteration",
        "Friday-WorkingHours-Morning",
    ]

    adapter = CicIds2017Adapter()
    dataset_builder = DatasetBuilder(window_size=20, stride=10)
    encoder = NetworkStateEncoder()
    future_builder = FutureStateDatasetBuilder(horizons=[1, 3, 5], sequence_length=5)

    results: dict[str, Any] = {}

    with torch.no_grad():
        for sess_name in unseen_sessions:
            stream = adapter.stream_zip_archive(
                archive_path=resolved_archive,
                chunksize=5000,
                max_rows_per_file=max_flows_per_session,
                session_filter=[sess_name],
            )
            chunks = list(stream)
            if not chunks:
                logger.warning("No flows streamed for unseen session %s", sess_name)
                continue

            feat_df = pd.concat([c[1] for c in chunks], ignore_index=True)
            meta_df = pd.concat([c[2] for c in chunks], ignore_index=True)
            n_flows = len(feat_df)

            combined_df = feat_df.copy()
            combined_df["scenario_id"] = sess_name
            combined_df["flow_start_time"] = np.arange(n_flows, dtype=float)
            combined_df["label_int"] = meta_df["binary_label"].values

            w_batch = dataset_builder.build_windows(combined_df)
            s_batch = encoder.encode_batch(w_batch)

            raw_ds = future_builder.build_future_pairs(s_batch, sequence_length=5)

            # Evaluate prediction error at k=1
            b = raw_ds.get_horizon(1)
            if b.num_pairs == 0:
                continue

            # Normalize using training scaler without refitting
            x_norm = preprocessor.transform(b.current_states)
            y_norm = preprocessor.transform(b.target_states)

            x_tensor = torch.from_numpy(x_norm).float()
            y_tensor = torch.from_numpy(y_norm).float()
            k_tensor = torch.full((b.num_pairs,), 1, dtype=torch.long)
            dt_tensor = torch.from_numpy(b.delta_times).float()

            pred = model(x_tensor, k_tensor, dt_tensor)
            pred_np = pred.cpu().numpy()

            # Prediction residual magnitude per sample
            residuals = np.mean((pred_np - y_norm) ** 2, axis=1)

            # Segment into benign vs attack if present
            labels = b.target_labels if b.target_labels is not None else np.zeros(b.num_pairs)
            benign_mask = labels == 0
            attack_mask = labels > 0

            mean_residual_benign = float(np.mean(residuals[benign_mask])) if np.any(benign_mask) else 0.0
            mean_residual_attack = float(np.mean(residuals[attack_mask])) if np.any(attack_mask) else float(np.mean(residuals))

            results[sess_name] = {
                "total_pairs": b.num_pairs,
                "attack_pairs": int(np.sum(attack_mask)),
                "benign_pairs": int(np.sum(benign_mask)),
                "mean_residual_overall": float(np.mean(residuals)),
                "mean_residual_attack": mean_residual_attack,
                "mean_residual_benign": mean_residual_benign,
                "anomaly_divergence_ratio": float(mean_residual_attack / max(mean_residual_benign, 1e-4)),
            }

    return results

