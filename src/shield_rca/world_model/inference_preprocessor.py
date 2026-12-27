"""TRINETRA Phase 6.6.2 Model-Specific Inference Preprocessing Pipeline & Compatibility Enforcer.

Guarantees exact training-to-inference parity across all registered candidate models:
- Loads each model's actual training-time preprocessing artifact (``preprocessor_v2.json`` or
  ``state_scaler.joblib`` + sibling metadata) and verifies SHA-256 hashes before use.
- Enforces feature dimension, canonical feature-order SHA-256, schema version, monotonic symlog,
  fitted train-only standardization, constant-feature masking, and documented clipping bounds.
- Strictly read-only (no runtime refitting) and guarded against accidental double transformation.
- Production ``best_model.pt`` remains isolated on its own ``PredictiveService`` pipeline.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Sequence

import joblib
import numpy as np

from ..forecasting_research.memmap_streaming import ResearchFeaturePreprocessorV2, symlog_transform
from ..network_state.state_schema import STATE_FEATURE_DIM, STATE_FEATURE_NAMES
from .research_registry import ArtifactIntegrityError, ModelCompatibilityError, ResearchModelRegistry


class DoubleTransformationError(ValueError):
    """Raised when already-preprocessed inputs are passed into raw-state inference normalization."""


class FeatureOrderError(ValueError):
    """Raised when input feature column order differs from the canonical model contract."""


CANONICAL_280D_ORDER_SHA256: str = hashlib.sha256(
    "|".join(STATE_FEATURE_NAMES).encode("utf-8")
).hexdigest()


@dataclass(frozen=True)
class ModelPreprocessingContract:
    """Version-controlled preprocessing specification for a single registered model."""

    model_id: str
    family: str
    expected_dim: int
    domain: str
    scaler_kind: str  # research_v2_json | standard_scaler_joblib | fusion_16d | none
    scaler_path: str | None
    scaler_sha256: str | None
    schema_version: str
    use_symlog: bool
    use_log1p: bool
    clip_z: float | None
    constant_feature_count: int
    train_rows_fitted: int
    feature_order_sha256: str | None
    enforce_constant_mask: bool
    production_isolated: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PreprocessingResult:
    """Preprocessed tensor plus audit/OOD quality metrics (zero mutation)."""

    transformed: np.ndarray
    effective_mask: np.ndarray
    contract: ModelPreprocessingContract
    input_stage: str
    output_stage: str
    input_l2_mean: float
    output_l2_mean: float
    ood_z_gt3_frac: float
    ood_z_gt12_frac: float
    constant_violation_frac: float
    raw_clipped_frac: float

    def summary_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.contract.model_id,
            "scaler_kind": self.contract.scaler_kind,
            "schema_version": self.contract.schema_version,
            "scaler_sha256": self.contract.scaler_sha256,
            "use_symlog": self.contract.use_symlog,
            "clip_z": self.contract.clip_z,
            "constant_feature_count": self.contract.constant_feature_count,
            "input_l2_mean": round(self.input_l2_mean, 4),
            "output_l2_mean": round(self.output_l2_mean, 4),
            "ood_z_gt3_frac": round(self.ood_z_gt3_frac, 4),
            "ood_z_gt12_frac": round(self.ood_z_gt12_frac, 4),
            "constant_violation_frac": round(self.constant_violation_frac, 4),
            "double_transform_guarded": True,
            "refitting_blocked": True,
        }


class CandidateInferencePreprocessor:
    """Read-only, artifact-verified runtime preprocessor matching a model's exact training contract."""

    def __init__(
        self,
        *,
        contract: ModelPreprocessingContract,
        v2_prep: ResearchFeaturePreprocessorV2 | None = None,
        sk_scaler: Any = None,
    ) -> None:
        self.contract = contract
        self._v2_prep = v2_prep
        self._sk_scaler = sk_scaler
        self.mean_ = v2_prep.mean_.copy() if v2_prep is not None else (
            np.asarray(getattr(sk_scaler, "mean_", np.zeros(contract.expected_dim)), dtype=np.float32)
            if sk_scaler is not None else np.zeros(contract.expected_dim, dtype=np.float32)
        )
        self.scale_ = v2_prep.scale_.copy() if v2_prep is not None else (
            np.asarray(getattr(sk_scaler, "scale_", np.ones(contract.expected_dim)), dtype=np.float32)
            if sk_scaler is not None else np.ones(contract.expected_dim, dtype=np.float32)
        )
        self.constant_mask_ = (
            v2_prep.constant_mask_.copy()
            if v2_prep is not None
            else (np.asarray(self.scale_, dtype=np.float32) < 1e-6)
        )

    @classmethod
    def from_registry(cls, model_id: str, registry: ResearchModelRegistry) -> "CandidateInferencePreprocessor":
        """Load and SHA-256-verify the exact preprocessing contract for ``model_id``."""
        entry = registry.get_model(model_id)
        if not entry.artifact_present:
            raise ArtifactIntegrityError(f"Model artifact absent for '{model_id}'")

        # 16-D fusion meta-models handle scaling internally inside candidate_f_bundle
        if entry.feature_dim == 16 and entry.family == "Candidate_F":
            contract = ModelPreprocessingContract(
                model_id=model_id,
                family=entry.family,
                expected_dim=16,
                domain=entry.domain,
                scaler_kind="fusion_16d",
                scaler_path=entry.scaler_path,
                scaler_sha256=None,
                schema_version="fusion-meta-16d",
                use_symlog=False,
                use_log1p=False,
                clip_z=None,
                constant_feature_count=0,
                train_rows_fitted=0,
                feature_order_sha256=None,
                enforce_constant_mask=False,
                production_isolated=True,
            )
            return cls(contract=contract)

        if not entry.scaler_path:
            raise ArtifactIntegrityError(
                f"Preprocessor artifact contract missing for '{model_id}' (dim={entry.feature_dim}); abstaining."
            )

        ver = registry.verify_integrity(model_id)
        sc_path = (
            Path(entry.scaler_path)
            if Path(entry.scaler_path).is_absolute()
            else (registry.repo_root / entry.scaler_path)
        )
        if not sc_path.is_file():
            raise ArtifactIntegrityError(f"Missing preprocessor artifact for '{model_id}': {sc_path}")

        suffix = sc_path.suffix.lower()
        order_hash = CANONICAL_280D_ORDER_SHA256 if entry.feature_dim == STATE_FEATURE_DIM else None

        if suffix == ".json":
            v2_prep = ResearchFeaturePreprocessorV2.load(sc_path)
            if int(v2_prep.feature_dim) != int(entry.feature_dim):
                raise ModelCompatibilityError(
                    f"Preprocessor dim mismatch for '{model_id}': {v2_prep.feature_dim} != {entry.feature_dim}"
                )
            if not v2_prep._fitted:
                raise ArtifactIntegrityError(f"Unfitted ResearchFeaturePreprocessorV2 for '{model_id}'")
            contract = ModelPreprocessingContract(
                model_id=model_id,
                family=entry.family,
                expected_dim=int(v2_prep.feature_dim),
                domain=entry.domain,
                scaler_kind="research_v2_json",
                scaler_path=entry.scaler_path,
                scaler_sha256=ver.get("scaler_sha256"),
                schema_version=v2_prep.SCHEMA_VERSION,
                use_symlog=bool(v2_prep.use_symlog),
                use_log1p=False,
                clip_z=float(v2_prep.clip_z),
                constant_feature_count=int(np.sum(v2_prep.constant_mask_)),
                train_rows_fitted=int(v2_prep.train_rows_fitted),
                feature_order_sha256=order_hash,
                enforce_constant_mask=True,
                production_isolated=(entry.family != "Production"),
            )
            return cls(contract=contract, v2_prep=v2_prep)

        if suffix == ".joblib":
            scaler = joblib.load(sc_path)
            n_in = int(getattr(scaler, "n_features_in_", len(getattr(scaler, "scale_", []))))
            if n_in != int(entry.feature_dim):
                raise ModelCompatibilityError(
                    f"StandardScaler dim mismatch for '{model_id}': {n_in} != {entry.feature_dim}"
                )
            meta_p = sc_path.with_name("state_preprocessor_meta.json")
            meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.is_file() else {}
            use_log1p = bool(meta.get("use_log1p", False))
            contract = ModelPreprocessingContract(
                model_id=model_id,
                family=entry.family,
                expected_dim=int(entry.feature_dim),
                domain=entry.domain,
                scaler_kind="standard_scaler_joblib",
                scaler_path=entry.scaler_path,
                scaler_sha256=ver.get("scaler_sha256"),
                schema_version=str(meta.get("schema_version", "1.0.0")),
                use_symlog=False,
                use_log1p=use_log1p,
                clip_z=float(meta["clip_z"]) if meta.get("clip_z") is not None else None,
                constant_feature_count=0,
                train_rows_fitted=int(getattr(scaler, "n_samples_seen_", [0])[0] if hasattr(scaler, "n_samples_seen_") and np.ndim(scaler.n_samples_seen_) > 0 else getattr(scaler, "n_samples_seen_", 0)),
                feature_order_sha256=order_hash,
                enforce_constant_mask=False,
                production_isolated=(entry.family != "Production"),
            )
            return cls(contract=contract, sk_scaler=scaler)

        raise ModelCompatibilityError(f"Unsupported preprocessor artifact format '{suffix}' for '{model_id}'")

    def fit(self, *args: Any, **kwargs: Any) -> None:  # pragma: no cover - defensive lock
        raise PermissionError("Runtime scaler refitting is strictly forbidden in CandidateInferencePreprocessor.")

    def partial_fit(self, *args: Any, **kwargs: Any) -> None:  # pragma: no cover - defensive lock
        raise PermissionError("Runtime partial_fit is strictly forbidden in CandidateInferencePreprocessor.")

    def validate_feature_order(self, feature_names: Sequence[str] | None) -> None:
        if feature_names is None:
            return
        if len(feature_names) != self.contract.expected_dim:
            raise FeatureOrderError(
                f"Feature count {len(feature_names)} != expected {self.contract.expected_dim} for {self.contract.model_id}"
            )
        if self.contract.expected_dim == STATE_FEATURE_DIM:
            if tuple(feature_names) != tuple(STATE_FEATURE_NAMES):
                raise FeatureOrderError(
                    f"Canonical 280-D feature order mismatch for {self.contract.model_id}"
                )

    def transform(
        self,
        states: np.ndarray,
        *,
        obs_mask: np.ndarray | None = None,
        input_stage: str = "raw_state",
        feature_names: Sequence[str] | None = None,
        enforce_constant_mask: bool | None = None,
    ) -> PreprocessingResult:
        """Transform raw state batch [N, D] or [T, D] cleanly with strict anti-leakage/double-transform guards."""
        if input_stage != "raw_state":
            raise DoubleTransformationError(
                f"Refusing double transformation: got input_stage='{input_stage}', expected 'raw_state'."
            )
        self.validate_feature_order(feature_names)

        arr = np.asarray(states)
        if arr.ndim == 1:
            arr_2d = arr.reshape(1, -1)
        elif arr.ndim == 2:
            arr_2d = arr
        else:
            raise ModelCompatibilityError(f"Expected 1D or 2D array for preprocessing, got shape {arr.shape}")

        if arr_2d.shape[1] != self.contract.expected_dim:
            raise ModelCompatibilityError(
                f"Feature dim mismatch for '{self.contract.model_id}': got {arr_2d.shape[1]}, expected {self.contract.expected_dim}"
            )
        if not np.issubdtype(arr_2d.dtype, np.number):
            raise ModelCompatibilityError(f"Non-numeric dtype '{arr_2d.dtype}' rejected by preprocessor")
        arr_f = arr_2d.astype(np.float64, copy=False)
        if not np.all(np.isfinite(arr_f)):
            raise ValueError("Input contains non-finite values (NaN or Inf) before preprocessing")

        if obs_mask is not None:
            m_arr = np.asarray(obs_mask, dtype=np.float32)
            if m_arr.ndim == 1:
                m_arr = np.broadcast_to(m_arr[None, :], arr_2d.shape).copy()
            if m_arr.shape != arr_2d.shape or not np.all(np.isfinite(m_arr)):
                raise ModelCompatibilityError(f"Invalid obs_mask shape/finiteness {m_arr.shape} vs {arr_2d.shape}")
            m_arr = np.where(m_arr > 0.5, 1.0, 0.0).astype(np.float32)
        else:
            m_arr = np.ones(arr_2d.shape, dtype=np.float32)

        in_norms = np.linalg.norm(arr_f, axis=1)
        input_l2_mean = float(np.mean(in_norms)) if len(in_norms) else 0.0

        use_const = self.contract.enforce_constant_mask if enforce_constant_mask is None else bool(enforce_constant_mask)

        if self._v2_prep is not None:
            raw_clipped_frac = float(np.mean(np.abs(arr_f) > 1e12))
            vals = symlog_transform(arr_f.astype(np.float32), clip_abs=1e12) if self._v2_prep.use_symlog else arr_f.astype(np.float32)
            z_raw = (vals - self._v2_prep.mean_[None, :]) / self._v2_prep.scale_[None, :]
            clip_z = float(self._v2_prep.clip_z)
            active_cols = ~self.constant_mask_
            ood_z_gt3_frac = float(np.mean((np.abs(z_raw[:, active_cols]) > 3.0))) if np.any(active_cols) else 0.0
            ood_z_gt12_frac = float(np.mean((np.abs(z_raw[:, active_cols]) > clip_z))) if np.any(active_cols) else 0.0
            const_viol_frac = (
                float(np.mean(np.abs(vals[:, self.constant_mask_]) > 1e-4))
                if np.any(self.constant_mask_) else 0.0
            )
            z = self._v2_prep.transform(arr_f.astype(np.float32), mask=m_arr)
            if use_const and np.any(self.constant_mask_):
                # Zero trained-constant columns so untrained live artifacts cannot inject spurious energy
                m_eff = m_arr.copy()
                m_eff[:, self.constant_mask_] = 0.0
                z = z * m_eff
            else:
                m_eff = m_arr
        elif self._sk_scaler is not None:
            raw_clipped_frac = 0.0
            x_in = np.log1p(np.maximum(arr_f, 0.0)) if self.contract.use_log1p else arr_f
            z = self._sk_scaler.transform(x_in).astype(np.float32)
            if self.contract.clip_z is not None:
                z = np.clip(z, -self.contract.clip_z, self.contract.clip_z)
            active_cols = ~self.constant_mask_
            ood_z_gt3_frac = float(np.mean(np.abs(z[:, active_cols]) > 3.0)) if np.any(active_cols) else 0.0
            ood_z_gt12_frac = float(np.mean(np.abs(z[:, active_cols]) > 12.0)) if np.any(active_cols) else 0.0
            const_viol_frac = 0.0
            m_eff = m_arr
            z = z * m_eff
        else:
            raise ArtifactIntegrityError(f"No valid transformer initialized for '{self.contract.model_id}'")

        z = np.nan_to_num(z, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
        out_norms = np.linalg.norm(z, axis=1)
        out_l2_mean = float(np.mean(out_norms)) if len(out_norms) else 0.0

        return PreprocessingResult(
            transformed=z,
            effective_mask=m_eff,
            contract=self.contract,
            input_stage=input_stage,
            output_stage=f"preprocessed:{self.contract.scaler_kind}",
            input_l2_mean=input_l2_mean,
            output_l2_mean=out_l2_mean,
            ood_z_gt3_frac=ood_z_gt3_frac,
            ood_z_gt12_frac=ood_z_gt12_frac,
            constant_violation_frac=const_viol_frac,
            raw_clipped_frac=raw_clipped_frac,
        )


def build_model_preprocessing_compatibility_matrix(
    registry: ResearchModelRegistry,
) -> list[dict[str, Any]]:
    """Audit and return preprocessing contract metadata for every registered model."""
    rows: list[dict[str, Any]] = []
    for entry_dict in registry.list_models():
        mid = entry_dict["model_id"]
        status = "VERIFIED"
        scaler_kind = "none"
        use_symlog = False
        use_log1p = False
        clip_z: Any = None
        const_cnt = 0
        train_rows = 0
        schema_ver = "N/A"
        err_msg = ""
        try:
            prep = CandidateInferencePreprocessor.from_registry(mid, registry)
            c = prep.contract
            scaler_kind = c.scaler_kind
            use_symlog = c.use_symlog
            use_log1p = c.use_log1p
            clip_z = c.clip_z
            const_cnt = c.constant_feature_count
            train_rows = c.train_rows_fitted
            schema_ver = c.schema_version
        except Exception as exc:
            status = "ABSTAIN_NO_PREPROCESSOR" if "Stat_" in mid else f"ERROR: {exc}"
            err_msg = str(exc)
        rows.append({
            "model_id": mid,
            "family": entry_dict["family"],
            "feature_dim": entry_dict["feature_dim"],
            "domain": entry_dict["domain"],
            "promotion_status": entry_dict["promotion_status"],
            "scaler_path": entry_dict["scaler_path"] or "NONE",
            "scaler_kind": scaler_kind,
            "schema_version": schema_ver,
            "use_symlog": use_symlog,
            "use_log1p": use_log1p,
            "clip_z": clip_z if clip_z is not None else "NONE",
            "constant_feature_count": const_cnt,
            "train_rows_fitted": train_rows,
            "checkpoint_present": bool(entry_dict["artifact_present"]),
            "contract_status": status,
            "notes": err_msg or entry_dict["preprocessing_requirements"],
        })
    return rows
