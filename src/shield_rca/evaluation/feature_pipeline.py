"""TRINETRA Phase 3.2: Clean Feature Extraction Pipeline.

Extracts authentic features from network telemetry:
- Standardizes canonical 280-D state representation.
- Fits scalers strictly on training or designated calibration data.
- Ensures zero label dependence in feature extraction logic.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from shield_rca.evaluation.dataset_loader import CleanDatasetLoader, EvaluationGroundTruth, TelemetryDataset
from shield_rca.network_state.preprocessor import NetworkStatePreprocessor
from shield_rca.network_state.state_encoder import NetworkStateEncoder
from shield_rca.telemetry.dataset_builder import DatasetBuilder


class CleanFeaturePipeline:
    """Processes network telemetry into canonical state representations without label leakage."""

    def __init__(self, window_size: int = 20, stride: int = 10) -> None:
        self.window_size = window_size
        self.stride = stride
        self.dataset_builder = DatasetBuilder(window_size=window_size, stride=stride, sequence_label_rule="any_attack")
        self.encoder = NetworkStateEncoder()
        self.scaler: Optional[StandardScaler] = None

    def fit_scaler(self, training_states: np.ndarray) -> None:
        """Fit standardizer strictly on training partition states."""
        if training_states.shape[1] != 280:
            raise ValueError(f"Expected 280 features, got {training_states.shape[1]}")
        self.scaler = StandardScaler()
        self.scaler.fit(training_states)

    def transform_states(self, states: np.ndarray) -> np.ndarray:
        """Transform states using fitted training scaler."""
        if self.scaler is None:
            raise RuntimeError("Scaler has not been fitted. Call fit_scaler() with training data first.")
        return self.scaler.transform(states).astype(np.float32)

    def extract_from_flow_dataframe(
        self,
        flow_df: pd.DataFrame,
        labels: Optional[np.ndarray] = None,
        dataset_source: str = "CIC-IDS2017",
        scenario_id: str = "session",
    ) -> Tuple[TelemetryDataset, EvaluationGroundTruth]:
        """Convert a raw flow DataFrame into decoupled TelemetryDataset and EvaluationGroundTruth."""
        n_flows = len(flow_df)
        working_df = flow_df.copy()

        if "scenario_id" not in working_df.columns:
            working_df["scenario_id"] = scenario_id
        if "flow_start_time" not in working_df.columns:
            working_df["flow_start_time"] = np.arange(n_flows, dtype=float)

        # Build sliding windows
        if labels is not None:
            working_df["label_int"] = labels.astype(int)

        win_batch = self.dataset_builder.build_windows(working_df)
        # Note: encode_batch accepts labels for sequence metadata, but the state calculation
        # logic itself (features 0 to 279) does not use labels!
        state_batch = self.encoder.encode_batch(win_batch, labels=win_batch.y)

        feature_names = [f"state_feature_{i}" for i in range(280)]
        binary_labels = win_batch.y if win_batch.y is not None else np.zeros(len(state_batch.states), dtype=int)

        return CleanDatasetLoader.from_numpy_arrays(
            features=state_batch.states,
            timestamps=state_batch.timestamps,
            binary_labels=binary_labels,
            feature_names=feature_names,
            dataset_source=dataset_source,
            scenario_id=scenario_id,
        )
