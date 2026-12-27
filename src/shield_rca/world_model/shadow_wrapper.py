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

import collections
import hashlib
import json
import logging
import queue
import threading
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
    dropped_evaluations: int = 0
    delayed_evaluations: int = 0
    queue_depth: int = 0
    aligned_comparisons: int = 0
    mean_cand_future_z_mae: float | None = None
    mean_cand_future_raw_mae: float | None = None
    mean_prod_future_raw_mae: float | None = None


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
    async_mode: bool = False
    max_queue_size: int = 256
    track_future_alignment: bool = True
    history_maxlen: int = 200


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

        # Async worker + telemetry synchronization
        self._lock = threading.Lock()
        self._shadow_queue: queue.Queue[tuple[Any, ...]] = queue.Queue(
            maxsize=max(1, int(self.config.max_queue_size))
        )
        self._stop_event = threading.Event()
        self._worker_thread: threading.Thread | None = None

        # Bounded comparison & alignment state
        maxlen = max(10, int(self.config.history_maxlen))
        self._comparison_history: collections.deque[dict[str, Any]] = collections.deque(maxlen=maxlen)
        self._aligned_history: collections.deque[dict[str, Any]] = collections.deque(maxlen=maxlen)
        self._step_counter: int = 0
        self._pending_targets: dict[int, list[dict[str, Any]]] = {}

        if self.config.enabled:
            self._init_candidate()
            if self.config.async_mode:
                self._ensure_worker()

    def enable(self) -> None:
        """Dynamically enable shadow evaluation."""
        self.config.enabled = True
        if not self._candidate_loaded:
            self._init_candidate()
        if self.config.async_mode:
            self._ensure_worker()
        logger.info("ShadowWorldModelWrapper: Shadow evaluation ENABLED")

    def disable(self) -> None:
        """Dynamically disable shadow evaluation."""
        self.config.enabled = False
        logger.info("ShadowWorldModelWrapper: Shadow evaluation DISABLED")

    def _ensure_worker(self) -> None:
        """Start background shadow inference worker thread if async_mode is enabled."""
        if self._worker_thread is not None and self._worker_thread.is_alive():
            return
        self._stop_event.clear()
        self._worker_thread = threading.Thread(
            target=self._shadow_worker_loop,
            daemon=True,
            name="trinetra-shadow-eval",
        )
        self._worker_thread.start()

    def _shadow_worker_loop(self) -> None:
        """Consume queued detached state snapshots asynchronously without blocking primary path."""
        while not self._stop_event.is_set() or not self._shadow_queue.empty():
            try:
                item = self._shadow_queue.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                (
                    state_copy,
                    horizons,
                    delta_t,
                    primary_result,
                    enqueued_at,
                    prod_predicted_states,
                    source_label,
                ) = item
                wait_ms = (time.perf_counter() - enqueued_at) * 1000.0
                if wait_ms > (self.config.timeout_seconds * 1000.0):
                    with self._lock:
                        self.stats.delayed_evaluations += 1
                self._run_shadow_inference(
                    state_copy=state_copy,
                    horizons=horizons,
                    delta_t=delta_t,
                    primary_result=primary_result,
                    prod_predicted_states=prod_predicted_states,
                    source_label=source_label,
                )
            except Exception as shadow_exc:
                with self._lock:
                    self.stats.total_shadow_errors += 1
                    self.stats.last_error = str(shadow_exc)
                    self.stats.last_error_time = time.time()
                logger.warning("Async shadow worker non-fatal error: %s", shadow_exc)
            finally:
                with self._lock:
                    self.stats.queue_depth = self._shadow_queue.qsize()
                self._shadow_queue.task_done()

    def flush_and_wait(self, timeout: float = 2.0) -> None:
        """Wait briefly for queued async shadow evaluations to drain."""
        if self._worker_thread is None or not self._worker_thread.is_alive():
            return
        deadline = time.perf_counter() + max(0.0, timeout)
        while self._shadow_queue.unfinished_tasks > 0 and time.perf_counter() < deadline:
            time.sleep(0.005)
        self.flush_shadow_logs()

    def flush_shadow_logs(self) -> None:
        """No-op base hook overridden by buffered subclasses."""
        return None

    def shutdown(self, timeout: float = 2.0) -> None:
        """Cleanly stop the background shadow worker thread if active."""
        self.flush_and_wait(timeout=timeout)
        self._stop_event.set()
        if self._worker_thread is not None and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=timeout)
        self.flush_shadow_logs()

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
        with self._lock:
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
        self.observe_primary_result(
            current_state=current_state,
            horizons=horizons,
            delta_t=delta_t,
            primary_result=primary_result,
            source_label=(source_summary or {}).get("source_type", "DIRECT_STATE"),
        )

        # 4. Return primary production result strictly unmodified
        return primary_result

    def observe_primary_result(
        self,
        current_state: np.ndarray,
        horizons: list[int] | int = 1,
        delta_t: float = 1.0,
        primary_result: dict[str, Any] | None = None,
        prod_predicted_states: dict[int, np.ndarray] | None = None,
        source_label: str = "DIRECT_STATE",
    ) -> None:
        """Detach state snapshot and dispatch either synchronously or to bounded async queue."""
        if not self.config.enabled:
            return
        try:
            state_copy = np.array(current_state, dtype=np.float32, copy=True)
            state_copy.setflags(write=False)
            p_res = primary_result or {}

            if self.config.async_mode:
                self._ensure_worker()
                try:
                    self._shadow_queue.put_nowait((
                        state_copy,
                        horizons,
                        delta_t,
                        p_res,
                        time.perf_counter(),
                        prod_predicted_states,
                        source_label,
                    ))
                    with self._lock:
                        self.stats.queue_depth = self._shadow_queue.qsize()
                except queue.Full:
                    with self._lock:
                        self.stats.dropped_evaluations += 1
                        self.stats.queue_depth = self._shadow_queue.qsize()
                    logger.debug("Shadow evaluation queue full (%d); dropped newest state snapshot", self.config.max_queue_size)
            else:
                self._run_shadow_inference(
                    state_copy=state_copy,
                    horizons=horizons,
                    delta_t=delta_t,
                    primary_result=p_res,
                    prod_predicted_states=prod_predicted_states,
                    source_label=source_label,
                )
        except Exception as shadow_exc:
            with self._lock:
                self.stats.total_shadow_errors += 1
                self.stats.last_error = str(shadow_exc)
                self.stats.last_error_time = time.time()
            logger.warning("Shadow inference encountered non-fatal error: %s", shadow_exc)

    def _align_arrived_state(
        self,
        state_copy: np.ndarray,
        scaled_actual: np.ndarray,
        cand_scaled_preds: dict[int, np.ndarray],
        cand_raw_preds: dict[int, np.ndarray],
        prod_predicted_states: dict[int, np.ndarray] | None,
        source_label: str,
    ) -> list[dict[str, Any]]:
        """Align arriving actual S_t with prior forecasts targeting step t, then enqueue future targets."""
        if not self.config.track_future_alignment:
            return []

        aligned_events: list[dict[str, Any]] = []
        with self._lock:
            self._step_counter += 1
            step_idx = self._step_counter
            due_items = self._pending_targets.pop(step_idx, [])

            for pending in due_items:
                cand_z_mae = float(np.mean(np.abs(scaled_actual - pending["cand_scaled"])))
                cand_raw_mae = (
                    float(np.mean(np.abs(state_copy - pending["cand_raw"])))
                    if pending.get("cand_raw") is not None
                    else None
                )
                prod_raw_mae = (
                    float(np.mean(np.abs(state_copy - pending["prod_raw"])))
                    if pending.get("prod_raw") is not None
                    else None
                )
                err_diff = (
                    float(cand_raw_mae - prod_raw_mae)
                    if (cand_raw_mae is not None and prod_raw_mae is not None)
                    else None
                )
                aligned = {
                    "origin_step": pending["origin_step"],
                    "target_step": step_idx,
                    "horizon": pending["horizon"],
                    "source_label": source_label,
                    "cand_z_mae": round(cand_z_mae, 6),
                    "cand_raw_mae": round(cand_raw_mae, 6) if cand_raw_mae is not None else None,
                    "prod_raw_mae": round(prod_raw_mae, 6) if prod_raw_mae is not None else None,
                    "raw_mae_diff_cand_minus_prod": round(err_diff, 6) if err_diff is not None else None,
                }
                self._aligned_history.append(aligned)
                aligned_events.append(aligned)

            # Update rolling alignment averages from bounded deque
            if aligned_events:
                self.stats.aligned_comparisons += len(aligned_events)
                z_vals = [e["cand_z_mae"] for e in self._aligned_history if e.get("cand_z_mae") is not None]
                c_raw = [e["cand_raw_mae"] for e in self._aligned_history if e.get("cand_raw_mae") is not None]
                p_raw = [e["prod_raw_mae"] for e in self._aligned_history if e.get("prod_raw_mae") is not None]
                self.stats.mean_cand_future_z_mae = round(float(np.mean(z_vals)), 6) if z_vals else None
                self.stats.mean_cand_future_raw_mae = round(float(np.mean(c_raw)), 6) if c_raw else None
                self.stats.mean_prod_future_raw_mae = round(float(np.mean(p_raw)), 6) if p_raw else None

            # Register current forecasts for future arrival t + k
            for k, cand_sc in cand_scaled_preds.items():
                target_step = step_idx + int(k)
                bucket = self._pending_targets.setdefault(target_step, [])
                bucket.append({
                    "origin_step": step_idx,
                    "horizon": int(k),
                    "cand_scaled": cand_sc,
                    "cand_raw": cand_raw_preds.get(k),
                    "prod_raw": (prod_predicted_states or {}).get(k),
                })

            # Cap pending target map cleanly
            if len(self._pending_targets) > 512:
                stale_keys = [t for t in self._pending_targets if t <= step_idx][:256]
                for sk in stale_keys:
                    self._pending_targets.pop(sk, None)

        return aligned_events

    def _record_comparison(self, shadow_record: dict[str, Any]) -> None:
        with self._lock:
            self._comparison_history.append(shadow_record)
            residuals = [
                f.get("scaled_residual_l1", 0.0)
                for rec in self._comparison_history
                for f in (rec.get("shadow_forecasts") or {}).values()
            ]
            if residuals:
                self.stats.mean_shadow_residual = round(float(np.mean(residuals)), 6)

    def get_shadow_telemetry(self, limit: int = 50) -> dict[str, Any]:
        """Thread-safe snapshot of shadow telemetry, paired comparisons, and alignment metrics."""
        with self._lock:
            lats = list(self.stats.shadow_latency_ms)
            p50 = round(float(np.percentile(lats, 50)), 4) if lats else None
            p95 = round(float(np.percentile(lats, 95)), 4) if lats else None
            mean_lat = round(float(np.mean(lats)), 4) if lats else None
            return {
                "enabled": bool(self.config.enabled),
                "async_mode": bool(self.config.async_mode),
                "candidate_ready": self.is_candidate_ready(),
                "candidate_dir": str(self.config.candidate_dir),
                "candidate_sha256": self._candidate_hash,
                "candidate_scaler_sha256": self._candidate_scaler_hash,
                "promotion_status": "EXPERIMENTAL / NOT PROMOTED",
                "active_production_checkpoint": "artifacts/world_model/best_model.pt",
                "stats": {
                    "total_primary_executions": self.stats.total_primary_executions,
                    "total_shadow_executions": self.stats.total_shadow_executions,
                    "total_shadow_errors": self.stats.total_shadow_errors,
                    "dropped_evaluations": self.stats.dropped_evaluations,
                    "delayed_evaluations": self.stats.delayed_evaluations,
                    "queue_depth": self._shadow_queue.qsize() if self.config.async_mode else 0,
                    "max_queue_size": self.config.max_queue_size,
                    "aligned_comparisons": self.stats.aligned_comparisons,
                    "mean_shadow_residual": self.stats.mean_shadow_residual,
                    "mean_cand_future_z_mae": self.stats.mean_cand_future_z_mae,
                    "mean_cand_future_raw_mae": self.stats.mean_cand_future_raw_mae,
                    "mean_prod_future_raw_mae": self.stats.mean_prod_future_raw_mae,
                    "shadow_latency_mean_ms": mean_lat,
                    "shadow_latency_p50_ms": p50,
                    "shadow_latency_p95_ms": p95,
                    "last_error": self.stats.last_error,
                },
                "recent_comparisons": list(self._comparison_history)[-max(1, limit):],
                "recent_alignments": list(self._aligned_history)[-max(1, limit):],
            }

    def _run_shadow_inference(
        self,
        state_copy: np.ndarray,
        horizons: list[int] | int,
        delta_t: float,
        primary_result: dict[str, Any],
        prod_predicted_states: dict[int, np.ndarray] | None = None,
        source_label: str = "DIRECT_STATE",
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
        horizon_list = sorted([horizons] if isinstance(horizons, int) else list(horizons))

        # Apply candidate's dedicated scaler
        scaled_input = self._candidate_scaler.transform(state_copy.reshape(1, -1)).astype(np.float32)

        shadow_forecasts: dict[int, dict[str, Any]] = {}
        cand_scaled_preds: dict[int, np.ndarray] = {}
        cand_raw_preds: dict[int, np.ndarray] = {}
        with torch.inference_mode():
            x_tensor = torch.from_numpy(scaled_input).to(self.config.device)
            for k in horizon_list:
                dt = float(delta_t * k)
                k_tensor = torch.tensor([k], dtype=torch.long, device=self.config.device)
                dt_tensor = torch.tensor([dt], dtype=torch.float, device=self.config.device)

                pred_scaled, delta_scaled = self._candidate_model(
                    x_tensor, k_tensor, dt_tensor, return_delta=True
                )
                pred_np = pred_scaled.detach().cpu().numpy()[0]
                delta_np = delta_scaled.detach().cpu().numpy()[0]
                cand_scaled_preds[k] = pred_np
                if self.config.track_future_alignment and hasattr(self._candidate_scaler, "inverse_transform"):
                    try:
                        cand_raw_preds[k] = self._candidate_scaler.inverse_transform(pred_np.reshape(1, -1))[0].astype(np.float32)
                    except Exception:
                        pass

                # Scaled residual magnitude as anomaly proxy
                residual_l1 = float(np.mean(np.abs(delta_np)))

                shadow_forecasts[k] = {
                    "horizon": k,
                    "delta_t": dt,
                    "predicted_state_norm": float(np.linalg.norm(pred_np)),
                    "predicted_delta_norm": float(np.linalg.norm(delta_np)),
                    "scaled_residual_l1": residual_l1,
                }

        aligned_events = self._align_arrived_state(
            state_copy=state_copy,
            scaled_actual=scaled_input[0],
            cand_scaled_preds=cand_scaled_preds,
            cand_raw_preds=cand_raw_preds,
            prod_predicted_states=prod_predicted_states,
            source_label=source_label,
        )

        latency_ms = (time.perf_counter() - t_start) * 1000.0
        with self._lock:
            self.stats.total_shadow_executions += 1
            self.stats.shadow_latency_ms.append(latency_ms)
            if len(self.stats.shadow_latency_ms) > 1000:
                self.stats.shadow_latency_ms.pop(0)

        primary_horizons = {
            fh.get("horizon"): fh
            for fh in (primary_result.get("forecast_horizons") or [])
            if isinstance(fh, dict) and fh.get("horizon") is not None
        }

        # Comparative shadow record
        shadow_record = {
            "timestamp": time.time(),
            "source_label": source_label,
            "latency_ms": round(latency_ms, 3),
            "candidate_sha256": self._candidate_hash,
            "candidate_scaler_sha256": self._candidate_scaler_hash,
            "shadow_forecasts": shadow_forecasts,
            "primary_forecasts": {
                k: {
                    "predicted_state_norm": primary_horizons[k].get("predicted_state_norm"),
                    "predicted_delta_norm": primary_horizons[k].get("predicted_delta_norm"),
                    "risk_score": (primary_horizons[k].get("risk_estimate") or {}).get("risk_score"),
                }
                for k in horizon_list if k in primary_horizons
            },
            "aligned_futures": aligned_events,
            "primary_trigger_decision": (primary_result.get("trigger_decision") or {}).get("decision") if isinstance(primary_result.get("trigger_decision"), dict) else None,
            "primary_aggregate_risk": (primary_result.get("trajectory_summary") or {}).get("aggregate_risk") if isinstance(primary_result.get("trajectory_summary"), dict) else None,
        }
        self._record_comparison(shadow_record)

        # Optional telemetry logging
        if self.config.log_shadow_predictions and self.config.shadow_log_path:
            self._write_shadow_log(shadow_record)

        return shadow_record

    def _resolve_shadow_log_path(self) -> Path:
        """Resolve shadow telemetry path, honoring TRINETRA_SHADOW_LOG_PATH when using default."""
        import os as _os
        default_rel = (
            "artifacts/world_model/candidates/cic_ids2017/"
            "phase2_3_temporal_residual_corrected/shadow_telemetry.jsonl"
        )
        cfg_norm = str(self.config.shadow_log_path).replace("\\", "/")
        env_shadow = _os.getenv("TRINETRA_SHADOW_LOG_PATH", "").strip()
        if env_shadow and cfg_norm == default_rel:
            return Path(env_shadow)
        return Path(self.config.shadow_log_path)

    def _write_shadow_log(self, record: dict[str, Any]) -> None:
        """Asynchronously or sequentially append shadow record to designated log file."""
        if not self.config.shadow_log_path:
            return
        try:
            log_path = self._resolve_shadow_log_path()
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
        prod_predicted_states: dict[int, np.ndarray] | None = None,
        source_label: str = "DIRECT_STATE",
    ) -> dict[str, Any] | None:
        """Run candidate inference with batched horizons, inference_mode, and paired alignment."""
        if not self._candidate_loaded and not self._init_candidate():
            return None

        if self._candidate_model is None or self._candidate_scaler is None:
            return None

        if state_copy.ndim != 1 or state_copy.shape[0] != STATE_FEATURE_DIM:
            raise ValueError(f"Shadow input invalid shape: {state_copy.shape}")
        if not np.all(np.isfinite(state_copy)):
            raise ValueError("Shadow input contains non-finite values (NaN or Inf)")

        t_start = time.perf_counter()
        horizon_list = sorted([horizons] if isinstance(horizons, int) else list(horizons))
        dt_list = [float(delta_t * k) for k in horizon_list]

        # Vectorized transform via dedicated candidate scaler
        scaled_input = self._candidate_scaler.transform(state_copy.reshape(1, -1)).astype(np.float32)

        shadow_forecasts: dict[int, dict[str, Any]] = {}
        cand_scaled_preds: dict[int, np.ndarray] = {}
        cand_raw_preds: dict[int, np.ndarray] = {}
        H = len(horizon_list)

        with torch.inference_mode():
            x_base = torch.from_numpy(scaled_input).to(self.config.device)
            if H == 1:
                k0, dt0 = horizon_list[0], dt_list[0]
                pred_scaled, delta_scaled = self._candidate_model(
                    x_base, self._get_cached_k(k0), self._get_cached_dt(dt0), return_delta=True
                )
            else:
                x_batch = x_base.expand(H, STATE_FEATURE_DIM)
                k_batch = torch.tensor(horizon_list, dtype=torch.long, device=self.config.device)
                dt_batch = torch.tensor(dt_list, dtype=torch.float32, device=self.config.device)
                pred_scaled, delta_scaled = self._candidate_model(
                    x_batch, k_batch, dt_batch, return_delta=True
                )

            pred_norms = torch.linalg.norm(pred_scaled, dim=1).detach().cpu().numpy()
            delta_norms = torch.linalg.norm(delta_scaled, dim=1).detach().cpu().numpy()
            residuals_l1 = torch.mean(torch.abs(delta_scaled), dim=1).detach().cpu().numpy()
            pred_np_all = pred_scaled.detach().cpu().numpy().astype(np.float32, copy=False)

        if self.config.track_future_alignment and hasattr(self._candidate_scaler, "inverse_transform"):
            try:
                raw_inv_all = self._candidate_scaler.inverse_transform(pred_np_all).astype(np.float32, copy=False)
            except Exception:
                raw_inv_all = None
        else:
            raw_inv_all = None

        for idx, (k, dt) in enumerate(zip(horizon_list, dt_list)):
            cand_scaled_preds[k] = pred_np_all[idx]
            if raw_inv_all is not None:
                cand_raw_preds[k] = raw_inv_all[idx]
            shadow_forecasts[k] = {
                "horizon": k,
                "delta_t": dt,
                "predicted_state_norm": float(pred_norms[idx]),
                "predicted_delta_norm": float(delta_norms[idx]),
                "scaled_residual_l1": float(residuals_l1[idx]),
            }

        aligned_events = self._align_arrived_state(
            state_copy=state_copy,
            scaled_actual=scaled_input[0],
            cand_scaled_preds=cand_scaled_preds,
            cand_raw_preds=cand_raw_preds,
            prod_predicted_states=prod_predicted_states,
            source_label=source_label,
        )

        latency_ms = (time.perf_counter() - t_start) * 1000.0
        with self._lock:
            self.stats.total_shadow_executions += 1
            self.stats.shadow_latency_ms.append(latency_ms)
            if len(self.stats.shadow_latency_ms) > 1000:
                self.stats.shadow_latency_ms.pop(0)

        primary_horizons = {
            fh.get("horizon"): fh
            for fh in (primary_result.get("forecast_horizons") or [])
            if isinstance(fh, dict) and fh.get("horizon") is not None
        }

        shadow_record = {
            "timestamp": time.time(),
            "source_label": source_label,
            "latency_ms": round(latency_ms, 3),
            "candidate_sha256": self._candidate_hash,
            "candidate_scaler_sha256": self._candidate_scaler_hash,
            "shadow_forecasts": shadow_forecasts,
            "primary_forecasts": {
                k: {
                    "predicted_state_norm": primary_horizons[k].get("predicted_state_norm"),
                    "predicted_delta_norm": primary_horizons[k].get("predicted_delta_norm"),
                    "risk_score": (primary_horizons[k].get("risk_estimate") or {}).get("risk_score"),
                }
                for k in horizon_list if k in primary_horizons
            },
            "aligned_futures": aligned_events,
            "primary_trigger_decision": (primary_result.get("trigger_decision") or {}).get("decision") if isinstance(primary_result.get("trigger_decision"), dict) else None,
            "primary_aggregate_risk": (primary_result.get("trajectory_summary") or {}).get("aggregate_risk") if isinstance(primary_result.get("trajectory_summary"), dict) else None,
        }
        self._record_comparison(shadow_record)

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
            log_path = self._resolve_shadow_log_path()
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(log_path, "a", encoding="utf-8") as f:
                for rec in self._telemetry_buffer:
                    f.write(json.dumps(rec) + "\n")
            self._telemetry_buffer.clear()
        except Exception as log_err:
            logger.debug("Failed flushing shadow logs: %s", log_err)


