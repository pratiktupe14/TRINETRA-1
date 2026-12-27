"""TRINETRA Phase 2.1: Full CIC-IDS2017 Candidate Validation Pipeline.

Scales World Model candidate training and benchmarking to the complete eligible
CIC-IDS2017 dataset (~2.83M raw flow records across all 8 session CSVs).

Key Architectural Enhancements:
1. Memory-Safe State Matrix Indexing (IndexedStateSequenceDataset):
   Avoids materializing 3+ GB of duplicated temporal sequences in RAM.
   Stores the unified 280-D state matrix (~263 MB) and slices windows [T=5, 280]
   on the fly in PyTorch DataLoader, keeping peak RAM < 350 MB.
2. Leakage-Free Protocol A Chronological Partitioning:
   Enforces (T + k_max = 10) boundary buffer across all sessions.
   Fitted StandardScaler strictly on Training split; val/test reuse without refitting.
3. Protocol C Unseen Attack-Family Isolation:
   Thursday-Infiltration and Friday-Botnet held out exclusively for unseen evaluation.
4. Cryptographic Protection:
   Guarantees production checkpoint 'artifacts/world_model/best_model.pt' is untouched.
"""

from __future__ import annotations

import collections
import gc
import hashlib
import json
import logging
import os
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator

import numpy as np
import pandas as pd
import psutil
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset

from ..network_state.preprocessor import NetworkStatePreprocessor
from ..network_state.state_encoder import NetworkStateBatch, NetworkStateEncoder
from ..network_state.state_schema import STATE_FEATURE_DIM, STATE_SCHEMA_VERSION
from ..telemetry.dataset_builder import DatasetBuilder
from ..telemetry.feature_schema import CANONICAL_FEATURE_DIM, CANONICAL_FEATURES
from .candidate_manager import (
    CandidateArtifactManager,
    DEFAULT_CANDIDATE_ROOT,
    PRODUCTION_CHECKPOINT_PATH,
)
from .candidates import (
    GRUDynamicsWorldModel,
    GRUAttentionDynamicsWorldModel,
    TemporalContextResidualModel,
)
from .checkpoint import load_world_model_checkpoint
from ..evaluation.cicids2017_adapter import (
    CIC_2017_SESSIONS,
    CicIds2017Adapter,
    CicIds2017QualityAudit,
)
from .loss import WorldModelLoss

logger = logging.getLogger(__name__)

EXPECTED_PRODUCTION_SHA256 = "78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4"
EPS_DENOM = 1.0

# Sessions used for Protocol A (Training / Validation / Holdout Test)
# Thursday-Infiltration and Friday-Morning (Botnet) are held out for Protocol C
PROTOCOL_A_TRAIN_SESSIONS = [
    "Monday-WorkingHours",
    "Tuesday-WorkingHours",
    "Wednesday-workingHours",
    "Thursday-WorkingHours-Morning-WebAttacks",
    "Friday-WorkingHours-Afternoon-PortScan",
    "Friday-WorkingHours-Afternoon-DDos",
]

PROTOCOL_C_UNSEEN_SESSIONS = [
    "Thursday-WorkingHours-Afternoon-Infilteration",
    "Friday-WorkingHours-Morning",
]


def compute_production_checkpoint_hash() -> str:
    """Compute SHA-256 hash of production best_model.pt."""
    p = PRODUCTION_CHECKPOINT_PATH.resolve()
    if not p.exists():
        raise FileNotFoundError(f"Production checkpoint missing: {p}")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def assert_production_checkpoint_preserved() -> None:
    """Assert production checkpoint SHA-256 invariant."""
    current_hash = compute_production_checkpoint_hash()
    if current_hash != EXPECTED_PRODUCTION_SHA256:
        raise RuntimeError(
            f"CRITICAL SECURITY FAILURE: Production checkpoint hash was modified!\n"
            f"Expected: {EXPECTED_PRODUCTION_SHA256}\n"
            f"Actual:   {current_hash}"
        )


class IndexedStateSequenceDataset(Dataset):
    """Memory-efficient PyTorch Dataset referencing a unified 280-D state matrix.

    Slices [T, 280] temporal sequences on the fly in __getitem__, requiring only
    the base state matrix in RAM (~263 MB) rather than duplicating 3+ GB of sequences.
    """

    def __init__(
        self,
        states_tensor: torch.Tensor,
        anchors: np.ndarray,
        targets: np.ndarray,
        k_values: np.ndarray,
        delta_times: np.ndarray,
        sequence_length: int = 5,
        labels: np.ndarray | None = None,
    ) -> None:
        super().__init__()
        self.states = states_tensor
        self.anchors = anchors.astype(np.int64)
        self.targets = targets.astype(np.int64)
        self.k_values = torch.from_numpy(k_values.astype(np.int64))
        self.delta_times = torch.from_numpy(delta_times.astype(np.float32))
        self.sequence_length = sequence_length
        self.labels = torch.from_numpy(labels.astype(np.int64)) if labels is not None else None

    def __len__(self) -> int:
        return len(self.anchors)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        pos = int(self.anchors[idx])
        targ = int(self.targets[idx])
        k = self.k_values[idx]
        dt = self.delta_times[idx]

        # Extract sequence [T, 280] on the fly
        if self.sequence_length > 1:
            x = self.states[pos - self.sequence_length + 1 : pos + 1]
        else:
            x = self.states[pos]

        y = self.states[targ]
        return x, k, dt, y


@dataclass(slots=True)
class FullCicIds2017DatasetPackage:
    """Container holding full-data splits and metadata."""

    train_ds: IndexedStateSequenceDataset
    val_ds: IndexedStateSequenceDataset
    test_ds: IndexedStateSequenceDataset
    preprocessor: NetworkStatePreprocessor
    total_raw_records: int
    total_usable_records: int
    total_state_windows: int
    session_counts: dict[str, int]
    train_count: int
    val_count: int
    test_count: int
    horizons: list[int]
    sequence_length: int
    raw_unscaled_train_states: np.ndarray


def build_full_cicids2017_datasets(
    archive_path: Path | str | None = None,
    window_size: int = 20,
    window_stride: int = 10,
    sequence_length: int = 5,
    horizons: list[int] | None = None,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
) -> FullCicIds2017DatasetPackage:
    """Stream all eligible Protocol A sessions, window, encode to 280-D, and construct datasets."""
    from ..config_paths import get_cicids2017_archive_path

    assert_production_checkpoint_preserved()

    if horizons is None:
        horizons = [1, 3, 5]

    archive_obj = Path(archive_path) if archive_path is not None else get_cicids2017_archive_path()
    if not archive_obj.exists():
        raise FileNotFoundError(f"Archive not found: {archive_obj}")

    adapter = CicIds2017Adapter()
    dataset_builder = DatasetBuilder(window_size=window_size, stride=window_stride)
    encoder = NetworkStateEncoder()
    audit = CicIds2017QualityAudit()

    all_states_list: list[np.ndarray] = []
    all_timestamps_list: list[np.ndarray] = []
    all_labels_list: list[np.ndarray] = []
    session_offsets: dict[str, tuple[int, int]] = {}
    session_flow_counts: dict[str, int] = {}

    current_state_offset = 0
    total_raw = 0
    total_usable = 0

    logger.info("Ingesting full eligible Protocol A sessions (%d sessions)...", len(PROTOCOL_A_TRAIN_SESSIONS))
    t0 = time.time()

    for sess_name in PROTOCOL_A_TRAIN_SESSIONS:
        sess_t0 = time.time()
        logger.info("Streaming session: %s...", sess_name)
        stream = adapter.stream_zip_archive(
            archive_path=archive_obj,
            chunksize=100_000,
            max_rows_per_file=None,  # Full file ingestion
            session_filter=[sess_name],
        )

        session_states_list: list[np.ndarray] = []
        session_ts_list: list[np.ndarray] = []
        session_lbl_list: list[np.ndarray] = []

        leftover_df = pd.DataFrame()
        session_flow_count = 0
        global_flow_idx = 0
        sess_raw = 0
        sess_usable = 0

        for chunk_sess_id, feat_chunk, meta_chunk, chunk_audit in stream:
            chunk_n = len(feat_chunk)
            session_flow_count += chunk_n
            sess_raw = chunk_audit.total_raw_rows
            sess_usable = chunk_audit.usable_rows

            ch_df = feat_chunk.copy()
            ch_df["scenario_id"] = sess_name
            ch_df["flow_start_time"] = np.arange(global_flow_idx, global_flow_idx + chunk_n, dtype=float)
            ch_df["label_int"] = meta_chunk["binary_label"].values
            global_flow_idx += chunk_n

            if not leftover_df.empty:
                curr_df = pd.concat([leftover_df, ch_df], ignore_index=True)
            else:
                curr_df = ch_df

            del feat_chunk, meta_chunk, ch_df
            n_curr = len(curr_df)
            if n_curr < window_size:
                leftover_df = curr_df
                continue

            n_win = (n_curr - window_size) // window_stride + 1
            next_start = n_win * window_stride

            feat_mat = curr_df[list(CANONICAL_FEATURES)].to_numpy(dtype=np.float32)
            ts_arr = curr_df["flow_start_time"].to_numpy(dtype=float)
            lbl_arr = curr_df["label_int"].to_numpy(dtype=int)

            win_X = np.empty((n_win, window_size, CANONICAL_FEATURE_DIM), dtype=np.float32)
            win_starts = np.empty(n_win, dtype=float)
            win_ends = np.empty(n_win, dtype=float)
            win_lbls = np.empty(n_win, dtype=int)

            for w_i in range(n_win):
                st = w_i * window_stride
                en = st + window_size
                win_X[w_i] = feat_mat[st:en]
                win_starts[w_i] = ts_arr[st]
                win_ends[w_i] = ts_arr[en - 1]
                win_lbls[w_i] = lbl_arr[en - 1]

            from ..telemetry.dataset_builder import WindowBatch
            wb_ch = WindowBatch(
                X=win_X,
                y=win_lbls,
                window_start_times=win_starts,
                window_end_times=win_ends,
                source_ids=[sess_name] * n_win,
                feature_names=list(CANONICAL_FEATURES),
                schema_version=STATE_SCHEMA_VERSION,
            )
            sb_ch = encoder.encode_batch(wb_ch)
            session_states_list.append(sb_ch.states)
            session_ts_list.append(sb_ch.timestamps)
            session_lbl_list.append(win_lbls)

            leftover_df = curr_df.iloc[next_start:].copy() if next_start < n_curr else pd.DataFrame()
            del curr_df, feat_mat, ts_arr, lbl_arr, win_X, wb_ch, sb_ch
            gc.collect()

        # Handle tail window at end of session
        if not leftover_df.empty and len(leftover_df) >= dataset_builder.min_points_per_window:
            tail_len = len(leftover_df)
            pad_len = window_size - tail_len
            win_feat = np.zeros((1, window_size, CANONICAL_FEATURE_DIM), dtype=np.float32)
            feat_mat = leftover_df[list(CANONICAL_FEATURES)].to_numpy(dtype=np.float32)
            win_feat[0, pad_len:] = feat_mat
            ts_arr = leftover_df["flow_start_time"].to_numpy(dtype=float)

            from ..telemetry.dataset_builder import WindowBatch
            wb_tail = WindowBatch(
                X=win_feat,
                y=np.array([leftover_df["label_int"].iloc[-1]]),
                window_start_times=np.array([ts_arr[0]]),
                window_end_times=np.array([ts_arr[-1]]),
                source_ids=[sess_name],
                feature_names=list(CANONICAL_FEATURES),
                schema_version=STATE_SCHEMA_VERSION,
            )
            sb_tail = encoder.encode_batch(wb_tail)
            session_states_list.append(sb_tail.states)
            session_ts_list.append(sb_tail.timestamps)
            session_lbl_list.append(np.array([leftover_df["label_int"].iloc[-1]]))
            del leftover_df, win_feat, wb_tail, sb_tail
            gc.collect()

        if not session_states_list:
            logger.warning("No state windows created for session %s", sess_name)
            continue

        sess_states = np.vstack(session_states_list)
        sess_ts = np.concatenate(session_ts_list)
        sess_lbls = np.concatenate(session_lbl_list)
        del session_states_list, session_ts_list, session_lbl_list
        gc.collect()

        n_windows = len(sess_states)
        session_offsets[sess_name] = (current_state_offset, current_state_offset + n_windows)
        current_state_offset += n_windows
        session_flow_counts[sess_name] = session_flow_count
        total_raw += sess_raw
        total_usable += sess_usable

        all_states_list.append(sess_states)
        all_timestamps_list.append(sess_ts)
        all_labels_list.append(sess_lbls)

        logger.info(
            "Session %s: %d flows -> %d state windows (%.2fs)",
            sess_name,
            session_flow_count,
            n_windows,
            time.time() - sess_t0,
        )

    total_windows = current_state_offset
    logger.info("Total Protocol A state windows encoded: %d across %d sessions in %.2fs", total_windows, len(session_offsets), time.time() - t0)

    # Concatenate all session states into a single unified matrix [total_windows, 280]
    unified_states = np.vstack(all_states_list).astype(np.float32)
    unified_timestamps = np.concatenate(all_timestamps_list).astype(np.float64)
    unified_labels = np.concatenate(all_labels_list).astype(np.int64)

    del all_states_list, all_timestamps_list, all_labels_list
    gc.collect()

    # 3. Build anchor and target index pairs per split with (T + k_max) boundary buffer
    k_max = max(horizons)
    T = sequence_length

    train_anchors: list[int] = []
    train_targets: list[int] = []
    train_ks: list[int] = []
    train_dts: list[float] = []

    val_anchors: list[int] = []
    val_targets: list[int] = []
    val_ks: list[int] = []
    val_dts: list[float] = []

    test_anchors: list[int] = []
    test_targets: list[int] = []
    test_ks: list[int] = []
    test_dts: list[float] = []

    for sess_name, (s_start, s_end) in session_offsets.items():
        s_len = s_end - s_start
        train_end = s_start + int(s_len * train_ratio)
        val_end = s_start + int(s_len * (train_ratio + val_ratio))

        for k in horizons:
            # Training split anchors: [s_start + T - 1, train_end - k_max)
            t_anchor_start = s_start + T - 1
            t_anchor_end = train_end - k_max
            for pos in range(t_anchor_start, t_anchor_end):
                train_anchors.append(pos)
                train_targets.append(pos + k)
                train_ks.append(k)
                train_dts.append(float(unified_timestamps[pos + k] - unified_timestamps[pos]))

            # Validation split anchors: [train_end + T - 1, val_end - k_max)
            v_anchor_start = train_end + T - 1
            v_anchor_end = val_end - k_max
            for pos in range(v_anchor_start, v_anchor_end):
                val_anchors.append(pos)
                val_targets.append(pos + k)
                val_ks.append(k)
                val_dts.append(float(unified_timestamps[pos + k] - unified_timestamps[pos]))

            # Holdout test split anchors: [val_end + T - 1, s_end - k_max)
            te_anchor_start = val_end + T - 1
            te_anchor_end = s_end - k_max
            for pos in range(te_anchor_start, te_anchor_end):
                test_anchors.append(pos)
                test_targets.append(pos + k)
                test_ks.append(k)
                test_dts.append(float(unified_timestamps[pos + k] - unified_timestamps[pos]))

    logger.info("Pairs constructed: Train=%d, Val=%d, Test=%d", len(train_anchors), len(val_anchors), len(test_anchors))

    # 4. Fit StandardScaler strictly on training split states
    # Extract unique state indices used in training
    train_state_indices = np.unique(train_anchors + train_targets)
    raw_train_states = unified_states[train_state_indices]

    preprocessor = NetworkStatePreprocessor(scaler_type="standard", use_log1p=False)
    preprocessor.fit(raw_train_states)
    logger.info("Fitted StandardScaler exclusively on %d training state vectors.", len(raw_train_states))

    # 5. Transform unified states matrix with training scaler (in-place or normalized array)
    normalized_states = preprocessor.transform(unified_states).astype(np.float32)
    normalized_states_tensor = torch.from_numpy(normalized_states).float()

    # Free raw states matrix to conserve RAM
    del unified_states
    gc.collect()

    train_ds = IndexedStateSequenceDataset(
        states_tensor=normalized_states_tensor,
        anchors=np.array(train_anchors, dtype=np.int64),
        targets=np.array(train_targets, dtype=np.int64),
        k_values=np.array(train_ks, dtype=np.int64),
        delta_times=np.array(train_dts, dtype=np.float32),
        sequence_length=sequence_length,
        labels=unified_labels[np.array(train_anchors, dtype=np.int64)],
    )

    val_ds = IndexedStateSequenceDataset(
        states_tensor=normalized_states_tensor,
        anchors=np.array(val_anchors, dtype=np.int64),
        targets=np.array(val_targets, dtype=np.int64),
        k_values=np.array(val_ks, dtype=np.int64),
        delta_times=np.array(val_dts, dtype=np.float32),
        sequence_length=sequence_length,
        labels=unified_labels[np.array(val_anchors, dtype=np.int64)],
    )

    test_ds = IndexedStateSequenceDataset(
        states_tensor=normalized_states_tensor,
        anchors=np.array(test_anchors, dtype=np.int64),
        targets=np.array(test_targets, dtype=np.int64),
        k_values=np.array(test_ks, dtype=np.int64),
        delta_times=np.array(test_dts, dtype=np.float32),
        sequence_length=sequence_length,
        labels=unified_labels[np.array(test_anchors, dtype=np.int64)],
    )

    return FullCicIds2017DatasetPackage(
        train_ds=train_ds,
        val_ds=val_ds,
        test_ds=test_ds,
        preprocessor=preprocessor,
        total_raw_records=total_raw,
        total_usable_records=total_usable,
        total_state_windows=total_windows,
        session_counts=session_flow_counts,
        train_count=len(train_anchors),
        val_count=len(val_anchors),
        test_count=len(test_anchors),
        horizons=horizons,
        sequence_length=sequence_length,
        raw_unscaled_train_states=raw_train_states,
    )


def run_stage_a_validation(
    package: FullCicIds2017DatasetPackage,
    manager: CandidateArtifactManager,
) -> dict[str, Any]:
    """Execute Stage A validation: model dimensions, forward/backward passes, checkpoints, and resource checks."""
    assert_production_checkpoint_preserved()
    logger.info("Executing Stage A Pipeline Validation...")

    # Mini-batch for sanity check
    loader = DataLoader(package.train_ds, batch_size=32, shuffle=False)
    x, k, dt, y = next(iter(loader))

    assert x.shape == (32, 5, 280), f"Unexpected input shape: {x.shape}"
    assert y.shape == (32, 280), f"Unexpected target shape: {y.shape}"
    assert k.shape == (32,), f"Unexpected k shape: {k.shape}"
    assert dt.shape == (32,), f"Unexpected dt shape: {dt.shape}"

    models = {
        "gru": GRUDynamicsWorldModel(state_dim=280, hidden_dim=128, num_layers=2),
        "gru_attention": GRUAttentionDynamicsWorldModel(state_dim=280, hidden_dim=128, num_layers=2),
        "temporal_residual": TemporalContextResidualModel(state_dim=280, hidden_dim=128, num_blocks=2),
    }

    cal_results: dict[str, Any] = {}
    criterion = WorldModelLoss(delta=1.0)

    for name, m in models.items():
        m.train()
        pred = m(x, k, dt)
        assert pred.shape == (32, 280), f"Model {name} output shape mismatch: {pred.shape}"
        loss = criterion(pred, y)
        loss_val = float(loss.item())
        assert np.isfinite(loss_val), f"Loss is not finite for {name}: {loss_val}"

        m.zero_grad()
        loss.backward()

        # Check gradients
        for p_name, param in m.named_parameters():
            if param.requires_grad and param.grad is not None:
                assert torch.all(torch.isfinite(param.grad)), f"Non-finite gradient in {name}.{p_name}"

        param_count = sum(p.numel() for p in m.parameters() if p.requires_grad)
        cal_results[name] = {
            "parameters": param_count,
            "loss": loss_val,
            "status": "PASS",
        }
        logger.info("Stage A: Model '%s' passed forward/backward verification (loss=%.4f)", name, loss_val)

    # Check candidate artifact isolation save/load
    test_exp = manager.create_experiment(
        experiment_name="stage_a_isolation_check",
        model_type="TemporalContextResidualModel",
        config={"state_dim": 280},
    )
    manager.save_candidate_model(test_exp, models["temporal_residual"], config={"state_dim": 280})
    loaded_m, _, _ = manager.load_candidate_model(test_exp)
    assert isinstance(loaded_m, TemporalContextResidualModel)

    # Check RAM
    vm = psutil.virtual_memory()
    return {
        "status": "STAGE_A_PASSED",
        "models": cal_results,
        "batch_shapes": {
            "x": list(x.shape),
            "y": list(y.shape),
            "k": list(k.shape),
            "dt": list(dt.shape),
        },
        "system_ram": {
            "total_gb": round(vm.total / (1024**3), 2),
            "available_gb": round(vm.available / (1024**3), 2),
            "percent_used": vm.percent,
        },
    }


def train_full_candidate(
    candidate_key: str,
    package: FullCicIds2017DatasetPackage,
    manager: CandidateArtifactManager,
    max_epochs: int = 10,
    batch_size: int = 128,
    learning_rate: float = 1e-3,
    weight_decay: float = 1e-4,
    patience: int = 4,
    seed: int = 42,
    device: str = "cpu",
    allow_collision: bool = True,
) -> dict[str, Any]:
    """Train a single candidate model on the full eligible training split with early stopping."""
    assert_production_checkpoint_preserved()

    torch.manual_seed(seed)
    np.random.seed(seed)

    if candidate_key == "gru":
        exp_name = "phase2_1_gru_full"
        model_type = "GRUDynamicsWorldModel"
        config = {
            "model_type": model_type,
            "state_dim": STATE_FEATURE_DIM,
            "hidden_dim": 128,
            "num_layers": 2,
            "dropout": 0.05,
            "max_horizon": 16,
            "horizons": package.horizons,
            "sequence_length": package.sequence_length,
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
        exp_name = "phase2_1_gru_attention_full"
        model_type = "GRUAttentionDynamicsWorldModel"
        config = {
            "model_type": model_type,
            "state_dim": STATE_FEATURE_DIM,
            "hidden_dim": 128,
            "num_layers": 2,
            "num_blocks": 2,
            "dropout": 0.05,
            "max_horizon": 16,
            "horizons": package.horizons,
            "sequence_length": package.sequence_length,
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
        exp_name = "phase2_1_temporal_residual_full"
        model_type = "TemporalContextResidualModel"
        config = {
            "model_type": model_type,
            "state_dim": STATE_FEATURE_DIM,
            "hidden_dim": 128,
            "num_blocks": 2,
            "dropout": 0.05,
            "max_horizon": 16,
            "horizons": package.horizons,
            "sequence_length": package.sequence_length,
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
        dataset_refs={"sessions": package.session_counts, "total_raw_records": package.total_raw_records},
        partition_refs={"train_pairs": package.train_count, "val_pairs": package.val_count},
        allow_collision=allow_collision,
    )

    # Save fitted training scaler in experiment dir
    package.preprocessor.save(exp_dir)

    model.to(device)
    loss_fn = WorldModelLoss(delta=1.0)
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=weight_decay)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="min", factor=0.5, patience=2, min_lr=1e-6
    )

    train_loader = DataLoader(package.train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(package.val_ds, batch_size=512, shuffle=False)

    best_val_loss = float("inf")
    best_weights: dict[str, Any] | None = None
    patience_counter = 0
    history: list[dict[str, float]] = []

    logger.info("Training full candidate '%s' on %d pairs (%d batches)...", exp_name, package.train_count, len(train_loader))
    t_start = time.time()

    for epoch in range(1, max_epochs + 1):
        epoch_t0 = time.time()
        model.train()
        train_losses: list[float] = []

        for x_b, k_b, dt_b, y_b in train_loader:
            x_b = x_b.to(device)
            k_b = k_b.to(device)
            dt_b = dt_b.to(device)
            y_b = y_b.to(device)

            optimizer.zero_grad(set_to_none=True)
            pred_b = model(x_b, k_b, dt_b)
            loss = loss_fn(pred_b, y_b)
            loss.backward()
            optimizer.step()

            train_losses.append(float(loss.item()))

        train_huber = float(np.mean(train_losses))

        # Validation phase
        model.eval()
        val_losses: list[float] = []
        val_maes: list[float] = []

        with torch.no_grad():
            for x_b, k_b, dt_b, y_b in val_loader:
                x_b = x_b.to(device)
                k_b = k_b.to(device)
                dt_b = dt_b.to(device)
                y_b = y_b.to(device)

                pred_b = model(x_b, k_b, dt_b)
                v_loss = loss_fn(pred_b, y_b)
                val_losses.append(float(v_loss.item()))

                mae = torch.mean(torch.abs(pred_b - y_b)).item()
                val_maes.append(float(mae))

        val_huber = float(np.mean(val_losses))
        val_mae = float(np.mean(val_maes))
        current_lr = float(optimizer.param_groups[0]["lr"])

        scheduler.step(val_huber)
        epoch_sec = time.time() - epoch_t0

        history.append({
            "epoch": epoch,
            "train_huber": train_huber,
            "val_huber": val_huber,
            "val_mae": val_mae,
            "lr": current_lr,
            "epoch_seconds": epoch_sec,
        })

        logger.info(
            "[%s] Epoch %2d/%2d | Train Huber: %.4f | Val Huber: %.4f | Val MAE: %.4f | LR: %.6f | %.1fs",
            exp_name,
            epoch,
            max_epochs,
            train_huber,
            val_huber,
            val_mae,
            current_lr,
            epoch_sec,
        )

        if val_huber < best_val_loss - 1e-5:
            best_val_loss = val_huber
            best_weights = {k: v.cpu().clone() for k, v in model.state_dict().items()}
            patience_counter = 0
        else:
            patience_counter += 1
            if patience_counter >= patience:
                logger.info("[%s] Early stopping triggered at epoch %d.", exp_name, epoch)
                break

    train_duration = time.time() - t_start

    # Restore best weights and save checkpoint
    if best_weights is not None:
        model.load_state_dict(best_weights)

    manager.save_candidate_model(
        exp_dir,
        model,
        config=config,
        metrics={
            "best_val_loss": best_val_loss,
            "epochs_completed": len(history),
            "train_duration_seconds": train_duration,
        },
    )

    manager.save_metrics(exp_dir, "training_history", {"history": history, "duration": train_duration})
    assert_production_checkpoint_preserved()

    return {
        "candidate_key": candidate_key,
        "experiment_dir": exp_dir,
        "model": model,
        "config": config,
        "history": history,
        "best_val_loss": best_val_loss,
        "epochs": len(history),
        "duration_seconds": train_duration,
    }


def evaluate_full_candidate(
    model: nn.Module,
    test_ds: IndexedStateSequenceDataset,
    batch_size: int = 256,
    horizons: list[int] | None = None,
    device: str = "cpu",
) -> dict[str, Any]:
    """Comprehensive test split evaluation across k in {1, 3, 5} with feature and group breakdowns."""
    if horizons is None:
        horizons = [1, 3, 5]

    loss_fn = WorldModelLoss(delta=1.0)
    model.eval()
    model.to(device)

    # Filter pairs per horizon
    horizon_results: dict[str, dict[str, Any]] = {}
    all_diffs: list[np.ndarray] = []
    all_rel_errors: list[np.ndarray] = []
    all_losses: list[float] = []

    # Slices for group attribution in 280-D space
    slice_continuous = slice(0, 150)
    slice_flags = slice(150, 198)
    slice_shape = slice(198, 264)
    slice_endpoints = slice(264, 270)
    slice_macro = slice(270, 280)

    # Tracking benign vs attack
    benign_diffs: list[np.ndarray] = []
    attack_diffs: list[np.ndarray] = []

    with torch.no_grad():
        for k in horizons:
            # Subset dataset to horizon k
            k_mask = (test_ds.k_values == k).numpy()
            indices_k = np.where(k_mask)[0]
            if len(indices_k) == 0:
                continue

            k_subset = torch.utils.data.Subset(test_ds, indices_k)
            k_loader = DataLoader(k_subset, batch_size=batch_size, shuffle=False)

            k_diffs: list[np.ndarray] = []
            k_sq_diffs: list[np.ndarray] = []
            k_rel_errs: list[np.ndarray] = []
            k_losses: list[float] = []

            for x_b, k_b, dt_b, y_b in k_loader:
                x_b = x_b.to(device)
                k_b = k_b.to(device)
                dt_b = dt_b.to(device)
                y_b = y_b.to(device)

                pred_b = model(x_b, k_b, dt_b)
                loss = loss_fn(pred_b, y_b)
                k_losses.append(float(loss.item()) * len(x_b))

                pred_np = pred_b.cpu().numpy()
                y_np = y_b.cpu().numpy()

                diff = np.abs(pred_np - y_np)
                denom = np.maximum(np.abs(y_np), EPS_DENOM)
                rel_err = diff / denom

                k_diffs.append(diff)
                k_sq_diffs.append((pred_np - y_np) ** 2)
                k_rel_errs.append(rel_err)

            cat_diff = np.vstack(k_diffs)
            cat_sq = np.vstack(k_sq_diffs)
            cat_rel = np.vstack(k_rel_errs)

            huber = float(sum(k_losses) / len(indices_k))
            mae = float(np.mean(cat_diff))
            mse = float(np.mean(cat_sq))
            rmse = float(np.sqrt(mse))
            mre = float(np.mean(cat_rel))

            horizon_results[f"k_{k}"] = {
                "loss": huber,
                "mae": mae,
                "mse": mse,
                "rmse": rmse,
                "mre": mre,
                "num_pairs": len(indices_k),
                "group_mae": {
                    "continuous": float(np.mean(cat_diff[:, slice_continuous])),
                    "tcp_flags": float(np.mean(cat_diff[:, slice_flags])),
                    "shape": float(np.mean(cat_diff[:, slice_shape])),
                    "endpoints": float(np.mean(cat_diff[:, slice_endpoints])),
                    "macro": float(np.mean(cat_diff[:, slice_macro])),
                },
            }

            all_diffs.append(cat_diff)
            all_rel_errors.append(cat_rel)
            all_losses.extend(k_losses)

    total_pairs = sum(len(d) for d in all_diffs)
    cat_all_diff = np.vstack(all_diffs)
    cat_all_rel = np.vstack(all_rel_errors)

    overall_mae = float(np.mean(cat_all_diff))
    overall_mse = float(np.mean(cat_all_diff ** 2))
    overall_rmse = float(np.sqrt(overall_mse))
    overall_mre = float(np.mean(cat_all_rel))
    overall_loss = float(sum(all_losses) / total_pairs)

    # Feature-wise errors across all 280 features
    feat_mae = np.mean(cat_all_diff, axis=0)
    top_5_best_idx = np.argsort(feat_mae)[:5].tolist()
    top_5_worst_idx = np.argsort(feat_mae)[-5:].tolist()

    # Benign vs Attack split
    if test_ds.labels is not None:
        benign_mask = (test_ds.labels == 0).numpy()
        attack_mask = (test_ds.labels == 1).numpy()
        benign_mae = float(np.mean(cat_all_diff[benign_mask])) if np.any(benign_mask) else overall_mae
        attack_mae = float(np.mean(cat_all_diff[attack_mask])) if np.any(attack_mask) else overall_mae
    else:
        benign_mae, attack_mae = overall_mae, overall_mae

    return {
        "overall": {
            "loss": overall_loss,
            "mae": overall_mae,
            "mse": overall_mse,
            "rmse": overall_rmse,
            "mre": overall_mre,
            "benign_mae": benign_mae,
            "attack_mae": attack_mae,
        },
        "per_horizon": horizon_results,
        "feature_group_errors": {
            "continuous": float(np.mean(cat_all_diff[:, slice_continuous])),
            "tcp_flags": float(np.mean(cat_all_diff[:, slice_flags])),
            "shape": float(np.mean(cat_all_diff[:, slice_shape])),
            "endpoints": float(np.mean(cat_all_diff[:, slice_endpoints])),
            "macro": float(np.mean(cat_all_diff[:, slice_macro])),
        },
        "feature_extremes": {
            "best_feature_indices": top_5_best_idx,
            "best_feature_maes": [float(feat_mae[i]) for i in top_5_best_idx],
            "worst_feature_indices": top_5_worst_idx,
            "worst_feature_maes": [float(feat_mae[i]) for i in top_5_worst_idx],
        },
    }


def evaluate_persistence_baseline_full(
    test_ds: IndexedStateSequenceDataset,
    batch_size: int = 256,
    horizons: list[int] | None = None,
) -> dict[str, Any]:
    """Evaluate Persistence Baseline S_{t+k} = S_t (last window of history) on test split."""
    if horizons is None:
        horizons = [1, 3, 5]

    horizon_results: dict[str, dict[str, float]] = {}
    all_diffs: list[np.ndarray] = []
    all_rel_errors: list[np.ndarray] = []

    for k in horizons:
        k_mask = (test_ds.k_values == k).numpy()
        indices_k = np.where(k_mask)[0]
        if len(indices_k) == 0:
            continue

        k_subset = torch.utils.data.Subset(test_ds, indices_k)
        loader = DataLoader(k_subset, batch_size=batch_size, shuffle=False)

        k_diffs: list[np.ndarray] = []
        k_rel: list[np.ndarray] = []

        for x_b, _, _, y_b in loader:
            # S_t is the last step in sequence [N, T, 280]
            pred_b = x_b[:, -1, :] if x_b.ndim == 3 else x_b
            pred_np = pred_b.numpy()
            y_np = y_b.numpy()

            diff = np.abs(pred_np - y_np)
            denom = np.maximum(np.abs(y_np), EPS_DENOM)
            rel = diff / denom

            k_diffs.append(diff)
            k_rel.append(rel)

        cat_diff = np.vstack(k_diffs)
        cat_rel = np.vstack(k_rel)

        mae = float(np.mean(cat_diff))
        mse = float(np.mean(cat_diff ** 2))
        rmse = float(np.sqrt(mse))
        mre = float(np.mean(cat_rel))

        horizon_results[f"k_{k}"] = {
            "mae": mae,
            "mse": mse,
            "rmse": rmse,
            "mre": mre,
            "num_pairs": len(indices_k),
        }

        all_diffs.append(cat_diff)
        all_rel_errors.append(cat_rel)

    cat_all_diff = np.vstack(all_diffs)
    cat_all_rel = np.vstack(all_rel_errors)

    return {
        "overall": {
            "mae": float(np.mean(cat_all_diff)),
            "mse": float(np.mean(cat_all_diff ** 2)),
            "rmse": float(np.sqrt(np.mean(cat_all_diff ** 2))),
            "mre": float(np.mean(cat_all_rel)),
        },
        "per_horizon": horizon_results,
    }


def evaluate_mean_state_baseline_full(
    train_ds: IndexedStateSequenceDataset,
    test_ds: IndexedStateSequenceDataset,
    batch_size: int = 256,
    horizons: list[int] | None = None,
) -> dict[str, Any]:
    """Evaluate Mean-State Baseline S_{t+k} = mu_train on test split."""
    if horizons is None:
        horizons = [1, 3, 5]

    # Compute training centroid strictly from training targets
    train_loader = DataLoader(train_ds, batch_size=512, shuffle=False)
    sum_targets = np.zeros(STATE_FEATURE_DIM, dtype=np.float64)
    total_train = 0

    for _, _, _, y_b in train_loader:
        sum_targets += np.sum(y_b.numpy(), axis=0)
        total_train += len(y_b)

    centroid = (sum_targets / total_train).astype(np.float32)

    horizon_results: dict[str, dict[str, float]] = {}
    all_diffs: list[np.ndarray] = []
    all_rel_errors: list[np.ndarray] = []

    for k in horizons:
        k_mask = (test_ds.k_values == k).numpy()
        indices_k = np.where(k_mask)[0]
        if len(indices_k) == 0:
            continue

        k_subset = torch.utils.data.Subset(test_ds, indices_k)
        loader = DataLoader(k_subset, batch_size=batch_size, shuffle=False)

        k_diffs: list[np.ndarray] = []
        k_rel: list[np.ndarray] = []

        for _, _, _, y_b in loader:
            y_np = y_b.numpy()
            diff = np.abs(centroid - y_np)
            denom = np.maximum(np.abs(y_np), EPS_DENOM)
            rel = diff / denom

            k_diffs.append(diff)
            k_rel.append(rel)

        cat_diff = np.vstack(k_diffs)
        cat_rel = np.vstack(k_rel)

        mae = float(np.mean(cat_diff))
        mse = float(np.mean(cat_diff ** 2))
        rmse = float(np.sqrt(mse))
        mre = float(np.mean(cat_rel))

        horizon_results[f"k_{k}"] = {
            "mae": mae,
            "mse": mse,
            "rmse": rmse,
            "mre": mre,
            "num_pairs": len(indices_k),
        }

        all_diffs.append(cat_diff)
        all_rel_errors.append(cat_rel)

    cat_all_diff = np.vstack(all_diffs)
    cat_all_rel = np.vstack(all_rel_errors)

    return {
        "overall": {
            "mae": float(np.mean(cat_all_diff)),
            "mse": float(np.mean(cat_all_diff ** 2)),
            "rmse": float(np.sqrt(np.mean(cat_all_diff ** 2))),
            "mre": float(np.mean(cat_all_rel)),
        },
        "per_horizon": horizon_results,
    }


def evaluate_protocol_c_unseen_full(
    model: nn.Module,
    preprocessor: NetworkStatePreprocessor,
    archive_path: Path | str | None = None,
    device: str = "cpu",
) -> dict[str, Any]:
    """Evaluate candidate model on held-out Protocol C sessions (Infiltration and Botnet)."""
    from ..config_paths import get_cicids2017_archive_path

    assert_production_checkpoint_preserved()
    resolved_archive = Path(archive_path) if archive_path is not None else get_cicids2017_archive_path()

    adapter = CicIds2017Adapter()
    dataset_builder = DatasetBuilder(window_size=20, stride=10)
    encoder = NetworkStateEncoder()
    model.eval()
    model.to(device)

    results: dict[str, Any] = {}

    for sess_name in PROTOCOL_C_UNSEEN_SESSIONS:
        stream = adapter.stream_zip_archive(
            archive_path=resolved_archive,
            chunksize=100_000,
            max_rows_per_file=None,  # Full file
            session_filter=[sess_name],
        )
        chunks = list(stream)
        if not chunks:
            continue

        feat_df = pd.concat([c[1] for c in chunks], ignore_index=True)
        meta_df = pd.concat([c[2] for c in chunks], ignore_index=True)
        n_flows = len(feat_df)

        combined_df = feat_df.copy()
        combined_df["scenario_id"] = sess_name
        combined_df["flow_start_time"] = np.arange(n_flows, dtype=float)
        combined_df["label_int"] = meta_df["binary_label"].values

        win_batch = dataset_builder.build_windows(combined_df)
        del combined_df, feat_df, meta_df, chunks
        gc.collect()

        state_batch = encoder.encode_batch(win_batch)
        del win_batch
        gc.collect()

        # Transform using training scaler (no refitting!)
        norm_states = preprocessor.transform(state_batch.states)
        norm_tensor = torch.from_numpy(norm_states).float()

        # Evaluate 1-step prediction residual across the sequence using batched evaluation
        n_win = len(norm_states)
        T = 5
        k = 1

        n_pairs = n_win - k - (T - 1)
        if n_pairs <= 0:
            continue

        pos_indices = np.arange(T - 1, n_win - k)
        anchors = pos_indices
        targets = pos_indices + k
        k_arr = np.full(n_pairs, k, dtype=np.int64)
        dt_arr = (state_batch.timestamps[targets] - state_batch.timestamps[anchors]).astype(np.float32)
        labels = state_batch.labels if state_batch.labels is not None else np.zeros(n_win, dtype=int)
        lbl_arr = labels[anchors]

        eval_ds = IndexedStateSequenceDataset(
            states_tensor=norm_tensor,
            anchors=anchors,
            targets=targets,
            k_values=k_arr,
            delta_times=dt_arr,
            sequence_length=T,
            labels=lbl_arr,
        )
        loader = DataLoader(eval_ds, batch_size=256, shuffle=False)

        batch_residuals: list[np.ndarray] = []

        with torch.no_grad():
            for x_b, k_b, dt_b, y_b in loader:
                x_b = x_b.to(device)
                k_b = k_b.to(device)
                dt_b = dt_b.to(device)
                y_b = y_b.to(device)

                pred_b = model(x_b, k_b, dt_b)
                # Mean Absolute Error per sample in batch: [B]
                res_b = torch.mean(torch.abs(pred_b - y_b), dim=1).cpu().numpy()
                batch_residuals.append(res_b)

        all_res = np.concatenate(batch_residuals)
        benign_mask = (lbl_arr == 0)
        attack_mask = (lbl_arr == 1)

        mean_res = float(np.mean(all_res)) if len(all_res) > 0 else 0.0
        mean_atk = float(np.mean(all_res[attack_mask])) if np.any(attack_mask) else mean_res
        mean_ben = float(np.mean(all_res[benign_mask])) if np.any(benign_mask) else mean_res

        results[sess_name] = {
            "total_windows": n_win,
            "total_pairs_evaluated": len(all_res),
            "attack_pairs": int(np.sum(attack_mask)),
            "benign_pairs": int(np.sum(benign_mask)),
            "mean_residual_overall": mean_res,
            "mean_residual_attack": mean_atk,
            "mean_residual_benign": mean_ben,
            "anomaly_divergence_ratio": float(mean_atk / mean_ben) if mean_ben > 0 else 1.0,
        }

    return results

