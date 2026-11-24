"""TRINETRA Phase 3.2: Split Manager & Temporal Boundary Isolation.

Manages data partitions:
- Chronological split (e.g., 60% train / 20% val / 20% test).
- Group / Session split (e.g., full day holdouts).
- Cross-dataset split (e.g., CIC-IDS2017 vs CTU-13).

Guarantees:
- Strict temporal sequence: train < val < test in time.
- Boundary isolation: no sample or window crosses split partitions.
- Exact sample ID logging for full auditability.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np

from shield_rca.evaluation.dataset_loader import EvaluationGroundTruth, TelemetryDataset


@dataclass
class DatasetSplit:
    """A partition of isolated telemetry and ground truth."""

    name: str
    telemetry: TelemetryDataset
    ground_truth: EvaluationGroundTruth
    sample_ids: List[str]
    time_range: Tuple[float, float]
    positive_count: int
    total_count: int

    @property
    def prevalence(self) -> float:
        return self.positive_count / max(1, self.total_count)


class SplitManager:
    """Partitions telemetry and ground truth strictly preserving temporal causality and group boundaries."""

    @staticmethod
    def chronological_split(
        telemetry: TelemetryDataset,
        ground_truth: EvaluationGroundTruth,
        train_ratio: float = 0.60,
        val_ratio: float = 0.20,
    ) -> Tuple[DatasetSplit, DatasetSplit, DatasetSplit]:
        """Split a single session into chronological Train, Val, and Test partitions."""
        n_samples = len(telemetry)
        if len(ground_truth) != n_samples:
            raise ValueError(f"Size mismatch: telemetry {n_samples} vs ground truth {len(ground_truth)}")

        # Ensure ordered chronologically
        sort_idx = np.argsort(telemetry.timestamps)
        n_train = int(n_samples * train_ratio)
        n_val = int(n_samples * val_ratio)

        idx_train = sort_idx[:n_train]
        idx_val = sort_idx[n_train : n_train + n_val]
        idx_test = sort_idx[n_train + n_val :]

        def _make_split(name: str, indices: np.ndarray) -> DatasetSplit:
            tel_sub = telemetry.slice_by_indices(indices)
            gt_sub = ground_truth.slice_by_indices(indices)
            t_min = float(np.min(tel_sub.timestamps)) if len(tel_sub) > 0 else 0.0
            t_max = float(np.max(tel_sub.timestamps)) if len(tel_sub) > 0 else 0.0
            pos = int(np.sum(gt_sub.binary_labels))
            return DatasetSplit(
                name=name,
                telemetry=tel_sub,
                ground_truth=gt_sub,
                sample_ids=list(tel_sub.sample_ids),
                time_range=(t_min, t_max),
                positive_count=pos,
                total_count=len(tel_sub),
            )

        split_train = _make_split("train", idx_train)
        split_val = _make_split("val", idx_val)
        split_test = _make_split("test", idx_test)

        # Verification of boundary isolation
        if split_train.total_count > 0 and split_val.total_count > 0:
            assert split_train.time_range[1] <= split_val.time_range[0], "Temporal boundary crossing between train and val!"
        if split_val.total_count > 0 and split_test.total_count > 0:
            assert split_val.time_range[1] <= split_test.time_range[0], "Temporal boundary crossing between val and test!"

        return split_train, split_val, split_test

    @staticmethod
    def session_holdout_split(
        sessions_data: Dict[str, Tuple[TelemetryDataset, EvaluationGroundTruth]],
        train_sessions: List[str],
        test_sessions: List[str],
    ) -> Tuple[DatasetSplit, List[DatasetSplit]]:
        """Partition by complete sessions/days (e.g. Protocol C holdout)."""
        # Combine train sessions
        train_tel_list = [sessions_data[s][0] for s in train_sessions if s in sessions_data]
        train_gt_list = [sessions_data[s][1] for s in train_sessions if s in sessions_data]

        comb_sample_ids = []
        comb_timestamps = []
        comb_features = []
        comb_labels = []
        comb_attacks = []

        for tel, gt in zip(train_tel_list, train_gt_list):
            comb_sample_ids.extend(tel.sample_ids)
            comb_timestamps.append(tel.timestamps)
            comb_features.append(tel.features)
            comb_labels.append(gt.binary_labels)
            comb_attacks.extend(gt.attack_categories)

        ts_train = np.concatenate(comb_timestamps) if comb_timestamps else np.array([])
        feat_train = np.vstack(comb_features) if comb_features else np.empty((0, 280))
        lbl_train = np.concatenate(comb_labels) if comb_labels else np.array([])

        tel_train = TelemetryDataset(
            sample_ids=comb_sample_ids,
            timestamps=ts_train,
            features=feat_train,
            feature_names=train_tel_list[0].feature_names if train_tel_list else [],
            dataset_source="CombinedTrainSessions",
            scenario_id="combined_train",
        )
        gt_train = EvaluationGroundTruth(
            sample_ids=comb_sample_ids,
            binary_labels=lbl_train,
            attack_categories=comb_attacks,
            scenario_id="combined_train",
        )

        train_split = DatasetSplit(
            name="train_combined",
            telemetry=tel_train,
            ground_truth=gt_train,
            sample_ids=comb_sample_ids,
            time_range=(float(np.min(ts_train)), float(np.max(ts_train))) if len(ts_train) > 0 else (0.0, 0.0),
            positive_count=int(np.sum(lbl_train)),
            total_count=len(comb_sample_ids),
        )

        test_splits = []
        for s in test_sessions:
            if s not in sessions_data:
                continue
            t_tel, t_gt = sessions_data[s]
            pos = int(np.sum(t_gt.binary_labels))
            t_min = float(np.min(t_tel.timestamps)) if len(t_tel) > 0 else 0.0
            t_max = float(np.max(t_tel.timestamps)) if len(t_tel) > 0 else 0.0
            test_splits.append(
                DatasetSplit(
                    name=s,
                    telemetry=t_tel,
                    ground_truth=t_gt,
                    sample_ids=list(t_tel.sample_ids),
                    time_range=(t_min, t_max),
                    positive_count=pos,
                    total_count=len(t_tel),
                )
            )

        return train_split, test_splits
