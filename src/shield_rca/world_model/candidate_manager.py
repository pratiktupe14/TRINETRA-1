"""Candidate Artifact Isolation and Experiment Management for CyberHeal AI.

Enforces strict isolation of candidate World Models trained on real CIC-IDS2017 data:
1. Designated root: artifacts/world_model/candidates/cic_ids2017/
2. Strict prohibition against overwriting artifacts/world_model/best_model.pt.
3. Zero automatic promotion of candidate models to production.
4. Experiment directory collision prevention.
5. Training-only scaler lifecycle: fit on train_states ONLY, save to experiment dir,
   reload for evaluation without refitting.
6. Unified logging and serialization of metrics, configurations, and manifests.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn

from ..network_state.preprocessor import NetworkStatePreprocessor
from ..network_state.state_schema import STATE_FEATURE_DIM, STATE_SCHEMA_VERSION

logger = logging.getLogger(__name__)

# Canonical paths
DEFAULT_CANDIDATE_ROOT = Path("artifacts/world_model/candidates/cic_ids2017")
PRODUCTION_CHECKPOINT_PATH = Path("artifacts/world_model/best_model.pt")
PRODUCTION_ROOT_DIR = Path("artifacts/world_model")


class CandidateArtifactError(Exception):
    """Raised when candidate isolation or artifact integrity constraints are violated."""


class ProductionProtectionError(CandidateArtifactError):
    """Raised when an operation attempts to target or overwrite the production checkpoint."""


def verify_candidate_path_safety(
    target_path: Path | str,
    candidate_root: Path | str = DEFAULT_CANDIDATE_ROOT,
) -> Path:
    """Verify that target_path is strictly isolated within the candidate directory tree.

    Guarantees:
    - Never equals artifacts/world_model/best_model.pt.
    - Never equals artifacts/world_model.
    - Path resolves inside candidate_root or an authorized candidate directory.

    Raises:
        ProductionProtectionError: If target_path targets production checkpoint or directory.
    """
    resolved_target = Path(target_path).resolve()
    resolved_prod_file = PRODUCTION_CHECKPOINT_PATH.resolve()
    resolved_prod_dir = PRODUCTION_ROOT_DIR.resolve()

    # Direct production check
    if resolved_target == resolved_prod_file:
        raise ProductionProtectionError(
            f"SECURITY VIOLATION: Attempted to target production checkpoint: {resolved_target}"
        )
    if resolved_target == resolved_prod_dir:
        raise ProductionProtectionError(
            f"SECURITY VIOLATION: Attempted to target production root directory: {resolved_target}"
        )

    # Check if target is inside production dir but outside candidate root
    try:
        resolved_target.relative_to(resolved_prod_dir)
        # It is inside artifacts/world_model, verify it is inside candidates
        resolved_candidates = Path(candidate_root).resolve()
        try:
            resolved_target.relative_to(resolved_candidates)
        except ValueError:
            # If not inside candidate_root, check if it's in candidates/
            candidates_dir = (resolved_prod_dir / "candidates").resolve()
            try:
                resolved_target.relative_to(candidates_dir)
            except ValueError:
                raise ProductionProtectionError(
                    f"SECURITY VIOLATION: Path {resolved_target} is inside production directory "
                    f"but outside authorized candidate trees."
                )
    except ValueError:
        # Outside artifacts/world_model entirely (e.g. tmp_path during tests) -> allowed
        pass

    return resolved_target


class CandidateArtifactManager:
    """Manages candidate model artifacts, fold scalers, and evaluation reports with zero leakage."""

    def __init__(self, root_dir: Path | str = DEFAULT_CANDIDATE_ROOT) -> None:
        self.root_dir = Path(root_dir)
        # Ensure path safety for root
        verify_candidate_path_safety(self.root_dir, candidate_root=self.root_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def create_experiment(
        self,
        experiment_name: str,
        model_type: str,
        config: dict[str, Any],
        seed: int = 42,
        dataset_refs: dict[str, Any] | None = None,
        partition_refs: dict[str, Any] | None = None,
        allow_collision: bool = False,
    ) -> Path:
        """Create a dedicated, collision-resistant experiment directory.

        Stores:
        - experiment_manifest.json
        - model_config.json
        - training.log

        Args:
            experiment_name: Name of the candidate experiment (e.g. 'gru_dynamics_run1').
            model_type: Class name of candidate architecture.
            config: Full model and training hyperparameters dictionary.
            seed: Random seed for deterministic reproducibility.
            dataset_refs: Provenance dictionary of ingested files.
            partition_refs: Split metadata (Protocol A/B/C references).
            allow_collision: If False, auto-increments suffix if directory exists.

        Returns:
            Path to created experiment directory.
        """
        exp_dir = self.root_dir / experiment_name
        verify_candidate_path_safety(exp_dir, candidate_root=self.root_dir)

        if exp_dir.exists() and not allow_collision:
            # Auto-increment suffix to prevent overwriting existing runs
            counter = 2
            while (self.root_dir / f"{experiment_name}_v{counter}").exists():
                counter += 1
            exp_dir = self.root_dir / f"{experiment_name}_v{counter}"
            verify_candidate_path_safety(exp_dir, candidate_root=self.root_dir)

        exp_dir.mkdir(parents=True, exist_ok=True)

        manifest = {
            "experiment_name": exp_dir.name,
            "model_type": model_type,
            "seed": seed,
            "state_schema_version": STATE_SCHEMA_VERSION,
            "state_dim": STATE_FEATURE_DIM,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "INITIALIZED",
            "is_production_candidate": True,
            "production_replacement_authorized": False,
            "dataset_refs": dataset_refs or {},
            "partition_refs": partition_refs or {},
            "weights_file": "candidate_model.pt",
            "scaler_file": "state_scaler.joblib",
            "config_file": "model_config.json",
        }

        manifest_path = exp_dir / "experiment_manifest.json"
        config_path = exp_dir / "model_config.json"
        log_path = exp_dir / "training.log"

        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)

        if not log_path.exists():
            with open(log_path, "w", encoding="utf-8") as f:
                f.write(
                    f"[{datetime.now(timezone.utc).isoformat()}] Experiment initialized: {exp_dir.name}\n"
                )

        logger.info("Initialized candidate experiment directory: %s", exp_dir)
        return exp_dir

    def fit_and_save_training_scaler(
        self,
        experiment_dir: Path | str,
        train_states: np.ndarray,
        scaler_type: str = "standard",
        use_log1p: bool = False,
    ) -> NetworkStatePreprocessor:
        """Fit NetworkStatePreprocessor EXCLUSIVELY on training data and serialize to experiment directory.

        Guarantees:
        - Scaler is fitted solely on train_states.
        - Validation and test sets are NEVER seen during fitting.
        - Serialized alongside model checkpoint for leak-free evaluation.

        Args:
            experiment_dir: Path to candidate experiment directory.
            train_states: 2D numpy array [N_train, 280] of training states.
            scaler_type: 'standard' or 'robust'.
            use_log1p: Whether to apply log1p to non-negative metrics.

        Returns:
            Fitted NetworkStatePreprocessor instance.
        """
        exp_dir = Path(experiment_dir)
        verify_candidate_path_safety(exp_dir, candidate_root=self.root_dir)

        if not isinstance(train_states, np.ndarray) or train_states.ndim != 2:
            raise ValueError(f"train_states must be 2D array [N, 280], got {type(train_states)}")
        if train_states.shape[1] != STATE_FEATURE_DIM:
            raise ValueError(
                f"Feature dim mismatch: expected {STATE_FEATURE_DIM}, got {train_states.shape[1]}"
            )

        preprocessor = NetworkStatePreprocessor(scaler_type=scaler_type, use_log1p=use_log1p)
        preprocessor.fit(train_states)
        preprocessor.save(exp_dir)

        # Update manifest
        manifest_path = exp_dir / "experiment_manifest.json"
        if manifest_path.exists():
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
            manifest["scaler_metadata"] = {
                "scaler_type": scaler_type,
                "use_log1p": use_log1p,
                "train_samples_fitted": len(train_states),
                "fitted_at": datetime.now(timezone.utc).isoformat(),
            }
            with open(manifest_path, "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=2)

        self.append_training_log(
            exp_dir,
            f"Fitted training scaler ({scaler_type}, use_log1p={use_log1p}) on {len(train_states)} states.",
        )
        return preprocessor

    def load_evaluation_scaler(self, experiment_dir: Path | str) -> NetworkStatePreprocessor:
        """Load fitted training scaler from experiment directory for leakage-free evaluation.

        Guarantees:
        - Reuses the saved training scaler without any refitting.
        - Raises FileNotFoundError if training scaler was never saved.
        """
        exp_dir = Path(experiment_dir)
        verify_candidate_path_safety(exp_dir, candidate_root=self.root_dir)

        preprocessor = NetworkStatePreprocessor.load(exp_dir)
        if not preprocessor.is_fitted:
            raise RuntimeError(
                f"Loaded scaler from {exp_dir} is not fitted! Scaler fitting must precede evaluation."
            )
        return preprocessor

    def save_candidate_model(
        self,
        experiment_dir: Path | str,
        model: nn.Module,
        config: dict[str, Any],
        metrics: dict[str, Any] | None = None,
    ) -> Path:
        """Save candidate model weights, config, and metrics strictly inside experiment directory.

        Guarantees:
        - Never writes to artifacts/world_model/best_model.pt.
        - Writes to <experiment_dir>/candidate_model.pt.
        - Updates experiment_manifest.json with final metrics.
        """
        exp_dir = Path(experiment_dir)
        verify_candidate_path_safety(exp_dir, candidate_root=self.root_dir)

        weights_path = exp_dir / "candidate_model.pt"
        verify_candidate_path_safety(weights_path, candidate_root=self.root_dir)

        torch.save(model.state_dict(), weights_path)

        manifest_path = exp_dir / "experiment_manifest.json"
        if manifest_path.exists():
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
            manifest["status"] = "TRAINED"
            manifest["weights_file"] = "candidate_model.pt"
            manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
            if metrics:
                manifest["training_summary_metrics"] = metrics
            with open(manifest_path, "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=2)

        self.append_training_log(exp_dir, f"Saved candidate model checkpoint: {weights_path.name}")
        return weights_path

    def load_candidate_model(
        self,
        experiment_dir: Path | str,
        device: str = "cpu",
    ) -> tuple[nn.Module, dict[str, Any], dict[str, Any]]:
        """Load candidate model, configuration, and manifest from experiment directory."""
        exp_dir = Path(experiment_dir)
        verify_candidate_path_safety(exp_dir, candidate_root=self.root_dir)

        weights_path = exp_dir / "candidate_model.pt"
        config_path = exp_dir / "model_config.json"
        manifest_path = exp_dir / "experiment_manifest.json"

        if not weights_path.exists() or not config_path.exists():
            raise FileNotFoundError(f"Missing candidate model files in {exp_dir}")

        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)

        manifest: dict[str, Any] = {}
        if manifest_path.exists():
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)

        model_type = manifest.get("model_type", config.get("model_type", "StateResidualDynamicsModel"))

        if model_type == "GRUDynamicsWorldModel":
            from .candidates import GRUDynamicsWorldModel

            model = GRUDynamicsWorldModel(
                state_dim=config.get("state_dim", STATE_FEATURE_DIM),
                hidden_dim=config.get("hidden_dim", 128),
                num_layers=config.get("num_layers", config.get("num_blocks", 2)),
                dropout=config.get("dropout", 0.05),
                max_horizon=config.get("max_horizon", 16),
                bidirectional=config.get("bidirectional", False),
            )
        elif model_type == "GRUAttentionDynamicsWorldModel":
            from .candidates import GRUAttentionDynamicsWorldModel

            model = GRUAttentionDynamicsWorldModel(
                state_dim=config.get("state_dim", STATE_FEATURE_DIM),
                hidden_dim=config.get("hidden_dim", 128),
                num_layers=config.get("num_layers", config.get("num_blocks", 2)),
                dropout=config.get("dropout", 0.05),
                max_horizon=config.get("max_horizon", 16),
            )
        elif model_type == "TemporalContextResidualModel":
            from .candidates import TemporalContextResidualModel

            model = TemporalContextResidualModel(
                state_dim=config.get("state_dim", STATE_FEATURE_DIM),
                hidden_dim=config.get("hidden_dim", 128),
                num_blocks=config.get("num_blocks", 2),
                dropout=config.get("dropout", 0.05),
                max_horizon=config.get("max_horizon", 16),
            )
        else:
            from .model import StateResidualDynamicsModel

            model = StateResidualDynamicsModel(
                state_dim=config.get("state_dim", STATE_FEATURE_DIM),
                hidden_dim=config.get("hidden_dim", 256),
                num_blocks=config.get("num_blocks", 2),
                dropout=config.get("dropout", 0.05),
                max_horizon=config.get("max_horizon", 16),
            )

        state_dict = torch.load(weights_path, map_location=device, weights_only=True)
        model.load_state_dict(state_dict)
        model.to(device)
        model.eval()

        return model, config, manifest

    def save_metrics(
        self,
        experiment_dir: Path | str,
        split: str,
        metrics: dict[str, Any],
    ) -> Path:
        """Save split-specific metrics (e.g. 'validation', 'test')."""
        exp_dir = Path(experiment_dir)
        verify_candidate_path_safety(exp_dir, candidate_root=self.root_dir)

        dest_file = exp_dir / f"{split}_metrics.json"
        with open(dest_file, "w", encoding="utf-8") as f:
            json.dump(metrics, f, indent=2)

        self.append_training_log(exp_dir, f"Recorded {split} metrics to {dest_file.name}")
        return dest_file

    def save_evaluation_report(
        self,
        experiment_dir: Path | str,
        report_data: dict[str, Any] | str,
        filename: str = "evaluation_report.json",
    ) -> Path:
        """Save structured evaluation report (JSON or Markdown)."""
        exp_dir = Path(experiment_dir)
        verify_candidate_path_safety(exp_dir, candidate_root=self.root_dir)

        dest_file = exp_dir / filename
        if isinstance(report_data, dict):
            with open(dest_file, "w", encoding="utf-8") as f:
                json.dump(report_data, f, indent=2)
        else:
            with open(dest_file, "w", encoding="utf-8") as f:
                f.write(report_data)

        self.append_training_log(exp_dir, f"Saved evaluation report to {dest_file.name}")
        return dest_file

    def append_training_log(self, experiment_dir: Path | str, message: str) -> None:
        """Append timestamped message to experiment training log."""
        exp_dir = Path(experiment_dir)
        verify_candidate_path_safety(exp_dir, candidate_root=self.root_dir)

        log_path = exp_dir / "training.log"
        ts = datetime.now(timezone.utc).isoformat()
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {message}\n")

    def list_experiments(self) -> list[dict[str, Any]]:
        """List all valid candidate experiments in the root directory."""
        experiments: list[dict[str, Any]] = []
        if not self.root_dir.exists():
            return experiments

        for p in sorted(self.root_dir.iterdir()):
            if p.is_dir() and (p / "experiment_manifest.json").exists():
                try:
                    with open(p / "experiment_manifest.json", "r", encoding="utf-8") as f:
                        manifest = json.load(f)
                    experiments.append(manifest)
                except Exception as exc:
                    logger.warning("Could not read manifest from %s: %s", p, exc)
        return experiments

