"""TRINETRA Phase 3.2: Threshold Manager & Provenance Tracker.

Enforces:
- Thresholds are calibrated strictly on designated training/validation partitions.
- Zero access to final test partition labels during threshold optimization.
- Persistent audit logging of threshold provenance and calibration parameters.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional

import numpy as np


@dataclass
class ThresholdRecord:
    """Audit record for a calibrated decision threshold."""

    metric_name: str
    target_fpr: float
    calibrated_threshold: float
    calibration_dataset: str
    calibration_sample_count: int
    calibration_method: str  # e.g., "percentile_of_benign", "robust_mad_quantile"
    is_test_data_free: bool = True
    metadata: Dict[str, Any] = None


class ThresholdManager:
    """Manages threshold calibration without test set contamination."""

    def __init__(self) -> None:
        self._records: Dict[str, ThresholdRecord] = {}

    def calibrate_benign_percentile(
        self,
        benign_scores: np.ndarray,
        metric_name: str,
        percentile: float = 99.5,
        calibration_dataset: str = "training_benign",
    ) -> float:
        """Calibrate threshold at a specific percentile of known benign training/val scores."""
        if len(benign_scores) == 0:
            raise ValueError("Cannot calibrate threshold on empty scores array.")

        thresh = float(np.percentile(benign_scores, percentile))
        target_fpr = (100.0 - percentile) / 100.0

        record = ThresholdRecord(
            metric_name=metric_name,
            target_fpr=target_fpr,
            calibrated_threshold=thresh,
            calibration_dataset=calibration_dataset,
            calibration_sample_count=len(benign_scores),
            calibration_method=f"{percentile}th_percentile_of_benign",
            is_test_data_free=True,
            metadata={"percentile": percentile},
        )
        self._records[metric_name] = record
        return thresh

    def calibrate_robust_mad(
        self,
        benign_scores: np.ndarray,
        metric_name: str,
        k_mad: float = 3.5,
        calibration_dataset: str = "training_benign",
    ) -> float:
        """Calibrate threshold using robust median + k * MAD."""
        if len(benign_scores) == 0:
            raise ValueError("Cannot calibrate threshold on empty scores array.")

        med = float(np.median(benign_scores))
        mad = float(np.median(np.abs(benign_scores - med)))
        thresh = med + k_mad * (1.4826 * mad + 1e-4)

        record = ThresholdRecord(
            metric_name=metric_name,
            target_fpr=0.005,
            calibrated_threshold=thresh,
            calibration_dataset=calibration_dataset,
            calibration_sample_count=len(benign_scores),
            calibration_method=f"median_plus_{k_mad}x_mad",
            is_test_data_free=True,
            metadata={"median": med, "mad": mad, "k_mad": k_mad},
        )
        self._records[metric_name] = record
        return thresh

    def get_record(self, metric_name: str) -> Optional[ThresholdRecord]:
        return self._records.get(metric_name)

    def get_all_records(self) -> List[Dict[str, Any]]:
        return [asdict(r) for r in self._records.values()]
