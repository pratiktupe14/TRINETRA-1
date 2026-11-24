"""Reproducible Partition Metadata and Split Generator for CIC-IDS2017.

Supports three distinct, mutually isolated evaluation protocols:
- Protocol A: Temporal Forecasting (intra-session causal chronological split).
- Protocol B: Multi-Class Classification (stratified holdout with rare-class protection).
- Protocol C: Zero-Day / Unseen Attack Generalization (family holdout for UnseenAttackEvaluator).

Guarantees:
- Zero data leakage (no scalers/imputers fit on validation or test sets).
- Session boundaries are never violated.
- Deterministic splits with fixed random seeds.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


@dataclass(slots=True, frozen=True)
class PartitionMetadata:
    """Detailed metadata describing a dataset partition split."""

    protocol_name: str
    description: str
    seed: int
    train_count: int
    val_count: int
    test_count: int
    train_sessions: list[str]
    val_sessions: list[str]
    test_sessions: list[str]
    rare_classes_distribution: dict[str, dict[str, int]]
    constraints: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CicIds2017PartitionManager:
    """Manages reproducible partitions for CIC-IDS-2017 evaluation experiments."""

    def __init__(self, random_seed: int = 42) -> None:
        self.random_seed = random_seed

    def generate_protocol_a_temporal_split(
        self,
        session_row_counts: dict[str, int],
        train_ratio: float = 0.70,
        val_ratio: float = 0.15,
        test_ratio: float = 0.15,
        window_size: int = 5,
        max_horizon: int = 5,
        horizons: list[int] | None = None,
    ) -> dict[str, Any]:
        """Generate intra-session chronological partition boundaries for temporal forecasting.

        Guarantees:
        - Strict temporal ordering: train < val < test within each session.
        - Zero cross-file window leakage: windows never span across sessions.
        - Boundary buffer exclusion: prevents sliding windows of length T and prediction
          horizons k in {1, 3, 5} from bridging adjacent partition intervals.

        Mathematical Indexing Convention:
        - All intervals use half-open indexing [start, end) where start is inclusive and end is exclusive.
        - An observation window of length T ending at anchor index pos spans [pos - T + 1, pos + 1).
          For the window to reside strictly inside partition [start, end), pos >= start + T - 1.
        - A future target state at horizon k is at index pos + k.
          For the target to reside strictly inside partition [start, end), pos + k < end => pos <= end - 1 - k.
        - Therefore, for any partition [start, end), valid anchor indices pos satisfy:
              start + T - 1 <= pos <= end - 1 - k
        - The boundary exclusion buffer between partition end and next partition is at least:
              buffer_size = (window_size - 1) + max_horizon
        - Minimum required partition length to form at least one pair:
              min_length = window_size + max_horizon
        """
        assert abs((train_ratio + val_ratio + test_ratio) - 1.0) < 1e-5, "Ratios must sum to 1.0"
        configured_horizons = sorted(horizons) if horizons is not None else [1, 3, 5]
        effective_max_k = max(max_horizon, max(configured_horizons) if configured_horizons else 1)
        T = max(1, int(window_size))
        min_required_len = T + effective_max_k
        buffer_size = (T - 1) + effective_max_k

        boundaries: dict[str, dict[str, Any]] = {}
        total_train = 0
        total_val = 0
        total_test = 0

        for session_id, count in session_row_counts.items():
            n_train = int(count * train_ratio)
            n_val = int(count * val_ratio)
            n_test = count - n_train - n_val

            train_start, train_end = 0, n_train
            val_start, val_end = n_train, n_train + n_val
            test_start, test_end = n_train + n_val, count

            # Calculate safe anchor ranges [anchor_start, anchor_end)
            # where pos in range(anchor_start, anchor_end) guarantees:
            # 1. pos - T + 1 >= start (no input from preceding partition)
            # 2. pos + effective_max_k < end (no target reaches next partition)
            train_insufficient = (train_end - train_start) < min_required_len
            val_insufficient = (val_end - val_start) < min_required_len
            test_insufficient = (test_end - test_start) < min_required_len

            train_anchor_start = train_start + T - 1 if not train_insufficient else train_start
            train_anchor_end = max(train_anchor_start, train_end - effective_max_k) if not train_insufficient else train_start

            val_anchor_start = val_start + T - 1 if not val_insufficient else val_start
            val_anchor_end = max(val_anchor_start, val_end - effective_max_k) if not val_insufficient else val_start

            test_anchor_start = test_start + T - 1 if not test_insufficient else test_start
            test_anchor_end = max(test_anchor_start, test_end - effective_max_k) if not test_insufficient else test_start

            boundaries[session_id] = {
                "train_range": (train_start, train_end),
                "val_range": (val_start, val_end),
                "test_range": (test_start, test_end),
                "train_anchor_range": (train_anchor_start, train_anchor_end),
                "val_anchor_range": (val_anchor_start, val_anchor_end),
                "test_anchor_range": (test_anchor_start, test_anchor_end),
                "buffer_size": buffer_size,
                "min_required_len": min_required_len,
                "train_insufficient": train_insufficient,
                "val_insufficient": val_insufficient,
                "test_insufficient": test_insufficient,
            }

            total_train += n_train
            total_val += n_val
            total_test += n_test

        return {
            "protocol": "Protocol_A_Temporal_Forecasting",
            "description": "Intra-session causal chronological split (70% train, 15% val, 15% test)",
            "split_ratios": {"train": train_ratio, "val": val_ratio, "test": test_ratio},
            "window_size": T,
            "max_horizon": effective_max_k,
            "horizons": configured_horizons,
            "buffer_size": buffer_size,
            "min_required_len": min_required_len,
            "indexing_convention": (
                "Half-open intervals [start, end) where end is exclusive. "
                "For window length T and horizon k, valid anchor pos satisfies: "
                "start + T - 1 <= pos <= end - 1 - k. "
                "Boundary exclusion buffer size = (T - 1) + k_max."
            ),
            "total_rows": sum(session_row_counts.values()),
            "train_rows": total_train,
            "val_rows": total_val,
            "test_rows": total_test,
            "session_boundaries": boundaries,
            "constraints": [
                "Windows must never span across different session_ids.",
                "Row order within each session is preserved as monotonic flow-completion sequence.",
                "Temporal evaluation metrics (MRE vs persistence) must be computed per session.",
                f"Boundary buffer of at least {buffer_size} flows is enforced between adjacent splits.",
                "No target state may cross partition end into subsequent splits.",
                "No input window may cross partition start into preceding splits.",
            ],
        }

    def generate_protocol_b_classification_split(
        self,
        labels_series: pd.Series,
        test_size: float = 0.20,
        val_size: float = 0.10,
    ) -> dict[str, Any]:
        """Generate stratified indices for multi-class classification evaluation."""
        rng = np.random.RandomState(self.random_seed)
        unique_classes = labels_series.unique()
        class_counts = labels_series.value_counts().to_dict()

        train_indices: list[int] = []
        val_indices: list[int] = []
        test_indices: list[int] = []

        for cls_name in unique_classes:
            cls_idx = np.where(labels_series.to_numpy() == cls_name)[0]
            n_cls = len(cls_idx)
            rng.shuffle(cls_idx)

            if n_cls < 3:
                # If too few samples, put all in train or replicate
                train_indices.extend(cls_idx.tolist())
            elif n_cls < 10:
                # Very rare class (e.g. Heartbleed)
                n_test = max(1, int(n_cls * test_size))
                n_val = max(1, int(n_cls * val_size))
                n_train = max(1, n_cls - n_test - n_val)
                test_indices.extend(cls_idx[:n_test].tolist())
                val_indices.extend(cls_idx[n_test : n_test + n_val].tolist())
                train_indices.extend(cls_idx[n_test + n_val :].tolist())
            else:
                n_test = int(n_cls * test_size)
                n_val = int(n_cls * val_size)
                n_train = n_cls - n_test - n_val
                test_indices.extend(cls_idx[:n_test].tolist())
                val_indices.extend(cls_idx[n_test : n_test + n_val].tolist())
                train_indices.extend(cls_idx[n_test + n_val :].tolist())

        rare_classes = {k: v for k, v in class_counts.items() if v < 100}

        return {
            "protocol": "Protocol_B_MultiClass_Classification",
            "description": "Stratified multi-class split with rare class preservation",
            "seed": self.random_seed,
            "train_count": len(train_indices),
            "val_count": len(val_indices),
            "test_count": len(test_indices),
            "class_distribution": class_counts,
            "rare_classes": rare_classes,
            "train_indices_count": len(train_indices),
            "val_indices_count": len(val_indices),
            "test_indices_count": len(test_indices),
            "constraints": [
                "Scalers and encoders must be fitted solely on train_indices.",
                "Focal loss or class re-weighting is required for classes with count < 100.",
                "Evaluation must report Macro-F1, Precision, and Recall per class.",
            ],
        }

    def generate_protocol_c_unseen_split(self) -> dict[str, Any]:
        """Generate session and family partitioning for Zero-Day Unseen Attack Evaluation."""
        return {
            "protocol": "Protocol_C_ZeroDay_Unseen_Generalization",
            "description": "Attack family holdout evaluating generalized anomaly detection",
            "train_sessions": [
                "Monday-WorkingHours",  # Benign
                "Tuesday-WorkingHours",  # Brute Force (FTP/SSH Patator)
                "Wednesday-workingHours",  # DoS (GoldenEye, Hulk, Slowhttptest, slowloris)
                "Thursday-WorkingHours-Morning-WebAttacks",  # Web Attacks
                "Friday-WorkingHours-Afternoon-DDos",  # DDoS
                "Friday-WorkingHours-Afternoon-PortScan",  # PortScan
            ],
            "unseen_holdout_sessions": [
                "Thursday-WorkingHours-Afternoon-Infilteration",  # Infiltration attack
                "Friday-WorkingHours-Morning",  # Botnet (ARES)
            ],
            "unseen_target_classes": ["Infiltration", "Bot"],
            "evaluation_metrics": [
                "AUROC on unseen attack vs. held-out benign",
                "Predictive Risk Score divergence",
                "False Positive Rate under benign baseline",
            ],
            "constraints": [
                "Zero Infiltration or Bot samples may appear in the training set.",
                "World Model must detect state distribution shifts through predictive risk alone.",
            ],
        }

    def export_partition_metadata(self, dest_path: Path | str, session_counts: dict[str, int]) -> Path:
        """Export all partition metadata to JSON."""
        dest = Path(dest_path)
        dest.parent.mkdir(parents=True, exist_ok=True)

        proto_a = self.generate_protocol_a_temporal_split(session_counts)
        proto_c = self.generate_protocol_c_unseen_split()

        payload = {
            "dataset": "CIC-IDS2017",
            "schema_version": "1.0.0",
            "seed": self.random_seed,
            "created_at": pd.Timestamp.now().isoformat(),
            "protocols": {
                "protocol_a_temporal": proto_a,
                "protocol_c_unseen": proto_c,
            },
        }

        with open(dest, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

        return dest

