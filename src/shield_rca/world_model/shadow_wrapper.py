"""Shadow-Mode World Model Wrapper for TRINETRA / CyberHeal AI.

Enables safe, non-intrusive parallel execution of candidate models (e.g. Candidate C)
alongside the production World Model without altering production outputs, incident triggers,
or CyberHeal remediation actions.

Strict Isolation Guarantees:
1. Primary production pipeline runs first and returns its genuine predictions.
2. Candidate model receives a detached, read-only copy of state telemetry.
3. Candidate model runs through its own dedicated scaler and inference engine.
4. Candidate predictions and residuals are written exclusively to shadow logs.
5. All candidate exceptions are caught and recorded; primary execution is never interrupted.
6. Trigger gate evaluation and CyberHeal agent actions are strictly bound to primary predictions.
7. Shadow execution can be enabled or disabled dynamically via configuration without restarts.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import torch

from ..network_state.state_schema import STATE_FEATURE_DIM, STATE_SCHEMA_VERSION
from .candidates import TemporalContextResidualModel
from .checkpoint import load_world_model_checkpoint
from .service import PredictiveService, predictive_service

logger = logging.getLogger(__name__)


@dataclass
class ShadowExecutionStats:
    """Telemetry and operational metrics for shadow execution."""

    total_primary_executions: int = 0
    total_shadow_executions: int = 0
    total_shadow_errors: int = 0
    last_error: str | None = None
    last_error_time: float | None = None
    shadow_latency_ms: list[float] = field(default_factory=list)
    mean_shadow_residual: float = 0.0


@dataclass
class ShadowConfig:
    """Configuration for shadow-mode candidate evaluation."""

    enabled: bool = False
    candidate_dir: str | Path = (
        "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected"
    )
    log_shadow_predictions: bool = True
    shadow_log_path: str | Path | None = (
        "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/shadow_telemetry.jsonl"
    )
    timeout_seconds: float = 0.5
    device: str = "cpu"


class ShadowWorldModelWrapper:
    """Non-intrusive shadow inference wrapper isolating Candidate C from production."""

    def __init__(
        self,
        primary_service: PredictiveService | None = None,
        config: ShadowConfig | None = None,
    ) -> None:
        self.primary_service = primary_service or predictive_service
        self.config = config or ShadowConfig()
        self.stats = ShadowExecutionStats()

        # Candidate C components
        self._candidate_model: torch.nn.Module | None = None
        self._candidate_scaler: Any = None
        self._candidate_config: dict[str, Any] | None = None
        self._candidate_loaded: bool = False
        self._candidate_hash: str | None = None
        self._candidate_scaler_hash: str | None = None

        if self.config.enabled:
            self._init_candidate()

    def enable(self) -> None:
        """Dynamically enable shadow evaluation."""
        self.config.enabled = True
        if not self._candidate_loaded:
            self._init_candidate()
        logger.info("ShadowWorldModelWrapper: Shadow evaluation ENABLED")

    def disable(self) -> None:
        """Dynamically disable shadow evaluation."""
        self.config.enabled = False
        logger.info("ShadowWorldModelWrapper: Shadow evaluation DISABLED")

    def _init_candidate(self) -> bool:
        """Initialize candidate model and scaler in isolated memory space."""
        cand_dir = Path(self.config.candidate_dir)
        weights_path = cand_dir / "candidate_model.pt"
        scaler_path = cand_dir / "state_scaler.joblib"
        config_path = cand_dir / "model_config.json"

        if not weights_path.exists():
            logger.warning("Shadow candidate weights not found at %s", weights_path)
            self.stats.last_error = f"Candidate weights missing: {weights_path}"
            return False

        if not scaler_path.exists():
            logger.warning("Shadow candidate scaler not found at %s", scaler_path)
            self.stats.last_error = f"Candidate scaler missing: {scaler_path}"
            return False

        try:
            self._candidate_hash = hashlib.sha256(weights_path.read_bytes()).hexdigest()
            self._candidate_scaler_hash = hashlib.sha256(scaler_path.read_bytes()).hexdigest()

            # Load config
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    self._candidate_config = json.load(f)
            else:
                self._candidate_config = {}

            # Instantiate Candidate C architecture
            model = TemporalContextResidualModel(
                state_dim=self._candidate_config.get("state_dim", STATE_FEATURE_DIM),
                hidden_dim=self._candidate_config.get("hidden_dim", 128),
                num_blocks=self._candidate_config.get("num_blocks", 2),
                dropout=self._candidate_config.get("dropout", 0.05),
                max_horizon=self._candidate_config.get("max_horizon", 16),
            )
            state_dict = torch.load(
                weights_path, map_location=self.config.device, weights_only=True
            )
            model.load_state_dict(state_dict)
            model.to(self.config.device)
            model.eval()

            self._candidate_model = model
            self._candidate_scaler = joblib.load(scaler_path)
            self._candidate_loaded = True
            logger.info(
                "Successfully initialized Shadow Candidate C (Weights SHA: %s...)",
                self._candidate_hash[:12] if self._candidate_hash else "None",
            )
            return True
        except Exception as exc:
            logger.error("Failed to initialize Shadow Candidate C: %s", exc)
            self.stats.last_error = f"Initialization error: {exc}"
            self.stats.total_shadow_errors += 1
            return False

    def is_candidate_ready(self) -> bool:
        """Check if candidate model and scaler are loaded and ready."""
        return self._candidate_loaded and self._candidate_model is not None and self._candidate_scaler is not None

    def execute_from_state(
        self,
        current_state: np.ndarray,
        horizons: list[int] | int = 1,
        delta_t: float = 1.0,
        asset_criticality: str = "MEDIUM",
        action_safety: str = "SAFE",
        target_ip: str | None = None,
        top_k: int = 5,
        source_summary: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute production pipeline with optional non-blocking shadow evaluation.

        Guarantee:
            Returns the primary production service's exact return dictionary.
            Never modifies production output or triggers downstream actions.
        """
        self.stats.total_primary_executions += 1

        # 1. Execute primary production path (UNMODIFIED)
        primary_result = self.primary_service.execute_from_state(
            current_state=current_state,
            horizons=horizons,
            delta_t=delta_t,
            asset_criticality=asset_criticality,
            action_safety=action_safety,
            target_ip=target_ip,
            top_k=top_k,
            source_summary=source_summary,
        )

        # 2. Early exit if shadow evaluation is disabled
        if not self.config.enabled:
            return primary_result

        # 3. Non-intrusive shadow candidate evaluation
        try:
            # Create detached read-only copy of state
            state_copy = np.copy(current_state).astype(np.float32)
            self._run_shadow_inference(
                state_copy=state_copy,
                horizons=horizons,
                delta_t=delta_t,
                primary_result=primary_result,
            )
        except Exception as shadow_exc:
            # Shield production from any candidate failure
            self.stats.total_shadow_errors += 1
            self.stats.last_error = str(shadow_exc)
            self.stats.last_error_time = time.time()
            logger.warning("Shadow inference encountered non-fatal error: %s", shadow_exc)

        # 4. Return primary production result strictly unmodified
        return primary_result

    def _run_shadow_inference(
        self,
        state_copy: np.ndarray,
        horizons: list[int] | int,
        delta_t: float,
        primary_result: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Run candidate inference in total isolation and record comparative metrics."""
        if not self._candidate_loaded and not self._init_candidate():
            return None

        if self._candidate_model is None or self._candidate_scaler is None:
            return None

        # Validate dimension and finite values
        if state_copy.ndim != 1 or state_copy.shape[0] != STATE_FEATURE_DIM:
            raise ValueError(f"Shadow input invalid shape: {state_copy.shape}")
        if not np.all(np.isfinite(state_copy)):
            raise ValueError("Shadow input contains non-finite values (NaN or Inf)")

        t_start = time.perf_counter()
        horizon_list = [horizons] if isinstance(horizons, int) else list(horizons)

        # Apply candidate's dedicated scaler
        scaled_input = self._candidate_scaler.transform(state_copy.reshape(1, -1)).astype(np.float32)

        shadow_forecasts: dict[int, dict[str, Any]] = {}
        with torch.no_grad():
            x_tensor = torch.from_numpy(scaled_input).to(self.config.device)
            for k in sorted(horizon_list):
                dt = float(delta_t * k)
                k_tensor = torch.tensor([k], dtype=torch.long, device=self.config.device)
                dt_tensor = torch.tensor([dt], dtype=torch.float, device=self.config.device)

                pred_scaled, delta_scaled = self._candidate_model(
                    x_tensor, k_tensor, dt_tensor, return_delta=True
                )
                pred_np = pred_scaled.cpu().numpy()[0]
                delta_np = delta_scaled.cpu().numpy()[0]

                # Scaled residual magnitude as anomaly proxy
                residual_l1 = float(np.mean(np.abs(delta_np)))

                shadow_forecasts[k] = {
                    "horizon": k,
                    "delta_t": dt,
                    "predicted_state_norm": float(np.linalg.norm(pred_np)),
                    "predicted_delta_norm": float(np.linalg.norm(delta_np)),
                    "scaled_residual_l1": residual_l1,
                }

        latency_ms = (time.perf_counter() - t_start) * 1000.0
        self.stats.total_shadow_executions += 1
        self.stats.shadow_latency_ms.append(latency_ms)
        if len(self.stats.shadow_latency_ms) > 1000:
            self.stats.shadow_latency_ms.pop(0)

        # Comparative shadow record
        shadow_record = {
            "timestamp": time.time(),
            "latency_ms": round(latency_ms, 3),
            "candidate_sha256": self._candidate_hash,
            "candidate_scaler_sha256": self._candidate_scaler_hash,
            "shadow_forecasts": shadow_forecasts,
            "primary_trigger_decision": (primary_result.get("trigger_decision") or {}).get("decision") if isinstance(primary_result.get("trigger_decision"), dict) else None,
            "primary_aggregate_risk": (primary_result.get("trajectory_summary") or {}).get("aggregate_risk") if isinstance(primary_result.get("trajectory_summary"), dict) else None,
        }

        # Optional telemetry logging
        if self.config.log_shadow_predictions and self.config.shadow_log_path:
            self._write_shadow_log(shadow_record)

        return shadow_record

    def _write_shadow_log(self, record: dict[str, Any]) -> None:
        """Asynchronously or sequentially append shadow record to designated log file."""
        try:
            log_path = Path(self.config.shadow_log_path)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
        except Exception as log_err:
            logger.debug("Failed writing shadow log: %s", log_err)


class OptimizedShadowWorldModelWrapper(ShadowWorldModelWrapper):
    """High-performance optimized shadow inference wrapper for Candidate C.

    Key Optimizations:
    1. torch.inference_mode(): Eliminates view tracking and version counter overhead.
    2. Cached Tensor Allocation: Pre-allocates horizon and delta_t tensors for common values (k in [1, 3, 5]).
    3. In-Memory Telemetry Buffering: Batches telemetry records in-memory and flushes in chunks
       (default batch_size=50) to eliminate synchronous per-step disk I/O bottlenecks.
    4. Vectorized PyTorch Metrics: Computes state norms and L1 residuals directly in PyTorch tensors
       prior to numpy conversion.
    5. Zero Isolation Leakage: Retains 100% strict exception shielding and returns unmodified primary results.
    """

    def __init__(
        self,
        primary_service: PredictiveService | None = None,
        config: ShadowConfig | None = None,
        buffer_flush_size: int = 50,
    ) -> None:
        super().__init__(primary_service=primary_service, config=config)
        self.buffer_flush_size = buffer_flush_size
        self._telemetry_buffer: list[dict[str, Any]] = []
        self._cached_k_tensors: dict[int, torch.Tensor] = {}
        self._cached_dt_tensors: dict[float, torch.Tensor] = {}

    def _get_cached_k(self, k: int) -> torch.Tensor:
        if k not in self._cached_k_tensors:
            self._cached_k_tensors[k] = torch.tensor([k], dtype=torch.long, device=self.config.device)
        return self._cached_k_tensors[k]

    def _get_cached_dt(self, dt: float) -> torch.Tensor:
        if dt not in self._cached_dt_tensors:
            self._cached_dt_tensors[dt] = torch.tensor([dt], dtype=torch.float, device=self.config.device)
        return self._cached_dt_tensors[dt]

    def _run_shadow_inference(
        self,
        state_copy: np.ndarray,
        horizons: list[int] | int,
        delta_t: float,
        primary_result: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Run candidate inference with optimized inference_mode and pre-cached tensors."""
        if not self._candidate_loaded and not self._init_candidate():
            return None

        if self._candidate_model is None or self._candidate_scaler is None:
            return None

        if state_copy.ndim != 1 or state_copy.shape[0] != STATE_FEATURE_DIM:
            raise ValueError(f"Shadow input invalid shape: {state_copy.shape}")
        if not np.all(np.isfinite(state_copy)):
            raise ValueError("Shadow input contains non-finite values (NaN or Inf)")

        t_start = time.perf_counter()
        horizon_list = [horizons] if isinstance(horizons, int) else list(horizons)

        # Vectorized transform via dedicated candidate scaler
        scaled_input = self._candidate_scaler.transform(state_copy.reshape(1, -1)).astype(np.float32)

        shadow_forecasts: dict[int, dict[str, Any]] = {}
        with torch.inference_mode():
            x_tensor = torch.from_numpy(scaled_input).to(self.config.device)
            for k in sorted(horizon_list):
                dt = float(delta_t * k)
                k_tensor = self._get_cached_k(k)
                dt_tensor = self._get_cached_dt(dt)

                pred_scaled, delta_scaled = self._candidate_model(
                    x_tensor, k_tensor, dt_tensor, return_delta=True
                )

                # Vectorized norms in PyTorch
                pred_norm = float(torch.linalg.norm(pred_scaled).item())
                delta_norm = float(torch.linalg.norm(delta_scaled).item())
                residual_l1 = float(torch.mean(torch.abs(delta_scaled)).item())

                shadow_forecasts[k] = {
                    "horizon": k,
                    "delta_t": dt,
                    "predicted_state_norm": pred_norm,
                    "predicted_delta_norm": delta_norm,
                    "scaled_residual_l1": residual_l1,
                }

        latency_ms = (time.perf_counter() - t_start) * 1000.0
        self.stats.total_shadow_executions += 1
        self.stats.shadow_latency_ms.append(latency_ms)
        if len(self.stats.shadow_latency_ms) > 1000:
            self.stats.shadow_latency_ms.pop(0)

        shadow_record = {
            "timestamp": time.time(),
            "latency_ms": round(latency_ms, 3),
            "candidate_sha256": self._candidate_hash,
            "candidate_scaler_sha256": self._candidate_scaler_hash,
            "shadow_forecasts": shadow_forecasts,
            "primary_trigger_decision": (primary_result.get("trigger_decision") or {}).get("decision") if isinstance(primary_result.get("trigger_decision"), dict) else None,
            "primary_aggregate_risk": (primary_result.get("trajectory_summary") or {}).get("aggregate_risk") if isinstance(primary_result.get("trajectory_summary"), dict) else None,
        }

        # Buffered logging to avoid per-request synchronous disk I/O
        if self.config.log_shadow_predictions and self.config.shadow_log_path:
            self._buffer_shadow_log(shadow_record)

        return shadow_record

    def _buffer_shadow_log(self, record: dict[str, Any]) -> None:
        """Buffer shadow records and flush in batches."""
        self._telemetry_buffer.append(record)
        if len(self._telemetry_buffer) >= self.buffer_flush_size:
            self.flush_shadow_logs()

    def flush_shadow_logs(self) -> None:
        """Flush in-memory telemetry buffer to disk."""
        if not self._telemetry_buffer or not self.config.shadow_log_path:
            return
        try:
            log_path = Path(self.config.shadow_log_path)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(log_path, "a", encoding="utf-8") as f:
                for rec in self._telemetry_buffer:
                    f.write(json.dumps(rec) + "\n")
            self._telemetry_buffer.clear()
        except Exception as log_err:
            logger.debug("Failed flushing shadow logs: %s", log_err)


