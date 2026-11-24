"""TRINETRA Phase 3.2: Schema Validator & Input Contract Enforcer.

Enforces strict input validation on TelemetryDataset:
- Zero NaN, Inf, or invalid float values.
- Monotonic timestamps within sessions.
- No duplicate sample identifiers.
- Dimension checks matching registered schema.
- Automatic rejection of leaked label attributes.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np

from shield_rca.evaluation.dataset_loader import TelemetryDataset
from shield_rca.evaluation.schema_registry import schema_registry


class ValidationError(ValueError):
    """Raised when telemetry fails contract validation."""
    pass


class SchemaValidator:
    """Validates that TelemetryDataset meets all strict contract invariants."""

    @staticmethod
    def validate_telemetry(telemetry: TelemetryDataset, expected_dim: Optional[int] = None) -> None:
        """Run full contract validation suite on telemetry."""
        # 1. Dimension validation
        n_samples, n_feats = telemetry.features.shape
        if expected_dim is not None and n_feats != expected_dim:
            raise ValidationError(
                f"Feature dimension violation: expected {expected_dim} features, but got {n_feats}."
            )
        if len(telemetry.feature_names) != n_feats:
            raise ValidationError(
                f"Feature name count mismatch: expected {n_feats}, but got {len(telemetry.feature_names)}."
            )

        # 2. NaN and Inf check
        if np.isnan(telemetry.features).any():
            nan_count = int(np.isnan(telemetry.features).sum())
            raise ValidationError(
                f"NaN values detected in telemetry features ({nan_count} NaNs). Silent imputation is strictly prohibited."
            )
        if np.isinf(telemetry.features).any():
            inf_count = int(np.isinf(telemetry.features).sum())
            raise ValidationError(
                f"Infinity values detected in telemetry features ({inf_count} Infs)."
            )

        # 3. Duplicate sample IDs check
        if len(set(telemetry.sample_ids)) != n_samples:
            duplicates = n_samples - len(set(telemetry.sample_ids))
            raise ValidationError(
                f"Duplicate sample IDs detected ({duplicates} duplicates). Sample IDs must be globally unique."
            )

        # 4. Monotonic timestamps check within session
        if n_samples > 1:
            diffs = np.diff(telemetry.timestamps)
            if (diffs < 0).any():
                inversion_idx = int(np.where(diffs < 0)[0][0])
                raise ValidationError(
                    f"Timestamp inversion detected at index {inversion_idx}: "
                    f"t[{inversion_idx}]={telemetry.timestamps[inversion_idx]} > "
                    f"t[{inversion_idx+1}]={telemetry.timestamps[inversion_idx+1]}."
                )

        # 5. Anti-leakage name checks
        forbidden = ["label", "y_true", "ground_truth", "attack_type", "is_malicious", "class"]
        for feat in telemetry.feature_names:
            lower = feat.lower()
            if any(f in lower for f in forbidden):
                raise ValidationError(
                    f"Data leakage detected: feature '{feat}' contains forbidden label-derived keyword."
                )
