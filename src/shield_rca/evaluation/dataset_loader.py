"""TRINETRA Phase 3.2: Clean Telemetry Dataset Loader & Ground Truth Isolator.

Enforces:
- Strict decoupling: TelemetryDataset contains ZERO ground truth labels.
- EvaluationGroundTruth is held in a completely separate interface.
- Inference components can only receive TelemetryDataset.
- Rejection of label-derived column names in telemetry features.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd


@dataclass
class TelemetryDataset:
    """Authentic network telemetry batch containing ZERO ground truth labels.

    This is the ONLY data object permitted into feature pipelines and inference runners.
    """

    sample_ids: List[str]
    timestamps: np.ndarray  # Shape: (N,) float timestamps in seconds
    features: np.ndarray    # Shape: (N, D) continuous telemetry features
    feature_names: List[str]
    dataset_source: str
    scenario_id: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        n_samples = len(self.sample_ids)
        if len(self.timestamps) != n_samples:
            raise ValueError(f"Length mismatch: sample_ids ({n_samples}) vs timestamps ({len(self.timestamps)})")
        if self.features.shape[0] != n_samples:
            raise ValueError(f"Length mismatch: sample_ids ({n_samples}) vs features ({self.features.shape[0]})")
        if self.features.shape[1] != len(self.feature_names):
            raise ValueError(f"Feature dim mismatch: {self.features.shape[1]} vs {len(self.feature_names)} names")

        # Anti-leakage check: Reject any feature containing label/class/attack
        forbidden = {"label", "y_true", "target", "attack", "ground_truth", "class", "is_attack"}
        for name in self.feature_names:
            lower = name.lower()
            if any(f in lower for f in forbidden):
                raise ValueError(
                    f"DATA LEAKAGE ATTEMPT: Forbidden feature name '{name}' detected in TelemetryDataset! "
                    "Ground truth labels must NEVER enter telemetry features."
                )

    def __len__(self) -> int:
        return len(self.sample_ids)

    def slice_by_indices(self, indices: np.ndarray) -> TelemetryDataset:
        """Create a sub-dataset containing only the specified indices."""
        return TelemetryDataset(
            sample_ids=[self.sample_ids[i] for i in indices],
            timestamps=self.timestamps[indices],
            features=self.features[indices],
            feature_names=list(self.feature_names),
            dataset_source=self.dataset_source,
            scenario_id=self.scenario_id,
            metadata=dict(self.metadata),
        )


@dataclass
class EvaluationGroundTruth:
    """Isolated ground-truth labels for scientific evaluation.

    Accessible ONLY to metric evaluation engines AFTER model inference has completed.
    Never passed to inference or calibration routines.
    """

    sample_ids: List[str]
    binary_labels: np.ndarray  # Shape: (N,) int {0, 1}
    attack_categories: List[str]
    scenario_id: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        n_samples = len(self.sample_ids)
        if len(self.binary_labels) != n_samples:
            raise ValueError(f"Length mismatch: sample_ids ({n_samples}) vs binary_labels ({len(self.binary_labels)})")
        if len(self.attack_categories) != n_samples:
            raise ValueError(f"Length mismatch: sample_ids ({n_samples}) vs attack_categories ({len(self.attack_categories)})")

    def __len__(self) -> int:
        return len(self.sample_ids)

    def slice_by_indices(self, indices: np.ndarray) -> EvaluationGroundTruth:
        """Create a sub-ground-truth containing only the specified indices."""
        return EvaluationGroundTruth(
            sample_ids=[self.sample_ids[i] for i in indices],
            binary_labels=self.binary_labels[indices],
            attack_categories=[self.attack_categories[i] for i in indices],
            scenario_id=self.scenario_id,
            metadata=dict(self.metadata),
        )

    def create_permuted_negative_control(self, seed: int = 42) -> EvaluationGroundTruth:
        """Create a permuted copy of labels for negative control testing."""
        rng = np.random.RandomState(seed)
        perm = rng.permutation(len(self.binary_labels))
        return EvaluationGroundTruth(
            sample_ids=list(self.sample_ids),
            binary_labels=self.binary_labels[perm],
            attack_categories=[self.attack_categories[i] for i in perm],
            scenario_id=self.scenario_id,
            metadata={"is_negative_control": True, "permutation_seed": seed},
        )


class CleanDatasetLoader:
    """Loads authentic telemetry and strictly partitions it into isolated dataset and ground truth."""

    @staticmethod
    def from_numpy_arrays(
        features: np.ndarray,
        timestamps: np.ndarray,
        binary_labels: np.ndarray,
        feature_names: List[str],
        attack_categories: Optional[List[str]] = None,
        dataset_source: str = "CIC-IDS2017",
        scenario_id: str = "default_session",
    ) -> Tuple[TelemetryDataset, EvaluationGroundTruth]:
        """Create decoupled TelemetryDataset and EvaluationGroundTruth objects."""
        n_samples = len(features)
        sample_ids = [f"{scenario_id}_seq_{i:07d}" for i in range(n_samples)]

        if attack_categories is None:
            attack_categories = ["ATTACK" if b == 1 else "BENIGN" for b in binary_labels]

        telemetry = TelemetryDataset(
            sample_ids=sample_ids,
            timestamps=timestamps.astype(np.float64),
            features=features.astype(np.float32),
            feature_names=feature_names,
            dataset_source=dataset_source,
            scenario_id=scenario_id,
            metadata={"sample_count": n_samples},
        )

        ground_truth = EvaluationGroundTruth(
            sample_ids=sample_ids,
            binary_labels=binary_labels.astype(int),
            attack_categories=attack_categories,
            scenario_id=scenario_id,
            metadata={"positive_count": int(np.sum(binary_labels))},
        )

        return telemetry, ground_truth
