"""Unified Predictive Intelligence Service for TRINETRA / CyberHeal AI.

Orchestrates the complete 8-stage predictive analysis pipeline:
    Telemetry (PCAP / CSV / Flow)
            ↓
    DatasetBuilder (F=78)
            ↓
    NetworkStateEncoder (S_t in R^280)
            ↓
    WorldModelInference (S_hat_{t+k})
            ↓
    PredictiveRiskEstimator (Bounded drift & infiltration risk)
            ↓
    AttackStageMapper (Defensive MITRE ATT&CK progression)
            ↓
    State Delta Attribution (Honest XAI driver decomposition)
            ↓
    PredictiveTriggerGate (Safety-first multi-factor gating)
            ↓
    PredictiveIncidentAdapter (Downstream incident handoff)

Strict Anti-Fabrication Principles:
- Computes genuine mathematical state transitions from trained PyTorch weights.
- Never mocks or simulates predictions when models or data are available.
- Distinguishes heuristic infiltration drift from calibrated probabilities.
- Sets mitre_technique to None by default (never hallucinates technique IDs).
- Enforces SAFE_MODE: no real OS modifications or unapproved firewall mutations.
"""

from __future__ import annotations

import hashlib
import io
import logging
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import torch

from ..network_state.state_encoder import NetworkStateEncoder
from ..network_state.state_schema import (
    STATE_FEATURE_DIM,
    STATE_FEATURE_NAMES,
    STATE_SCHEMA_VERSION,
)
from ..telemetry.dataset_builder import DatasetBuilder
from ..telemetry.feature_schema import CANONICAL_FEATURE_DIM, CANONICAL_FEATURES
from .checkpoint import load_world_model_checkpoint
from .explainability import ForecastExplanation, explain_forecast
from .inference import WorldModelInference
from .risk_estimator import (
    HorizonRiskEstimate,
    PredictiveRiskEstimator,
    RiskTrajectory,
)
from .stage_mapper import AttackStage, AttackStageMapper, StageMappingResult
from .trigger_gate import (
    ActionSafety,
    AssetCriticality,
    PredictiveTriggerGate,
    TriggerDecision,
    TriggerDecisionType,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Custom Exceptions for Structured Error Handling
# ---------------------------------------------------------------------------


class PredictivePipelineError(Exception):
    """Base exception for predictive pipeline errors."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class CorruptedTelemetryError(PredictivePipelineError):
    """Raised when telemetry payload cannot be parsed or decoded."""


class UnsupportedTelemetryFormatError(PredictivePipelineError):
    """Raised when an unsupported file type or encoding is supplied."""


class MissingModelCheckpointError(PredictivePipelineError):
    """Raised when required World Model checkpoint cannot be found on disk."""


class InvalidStateDimensionError(PredictivePipelineError):
    """Raised when input state vector or flow vector violates schema dimensions."""


class InsufficientTelemetryError(PredictivePipelineError):
    """Raised when telemetry has 0 flows or is insufficient to build a window."""


# ---------------------------------------------------------------------------
# Predictive Service Implementation
# ---------------------------------------------------------------------------


class PredictiveService:
    """Service facade connecting real telemetry ingestion to the World Model."""

    def __init__(
        self,
        model_dir: Path | str = "artifacts/world_model",
        device: str = "cpu",
        window_size: int = 20,
        stride: int = 10,
        risk_sensitivity: float = 1.5,
        infiltration_sensitivity: float = 2.0,
    ) -> None:
        self.model_dir = Path(model_dir)
        self.device = device
        self.window_size = window_size
        self.stride = stride

        # Initialize sub-modules
        self.dataset_builder = DatasetBuilder(
            window_size=window_size,
            stride=stride,
            min_points_per_window=1,
        )
        self.encoder = NetworkStateEncoder()
        self.risk_estimator = PredictiveRiskEstimator(
            risk_sensitivity=risk_sensitivity,
            infiltration_sensitivity=infiltration_sensitivity,
        )
        self.stage_mapper = AttackStageMapper()
        self.trigger_gate = PredictiveTriggerGate()
        self._incident_adapter: Any = None

        # Lazy model cache
        self._model: Any = None
        self._config: dict[str, Any] | None = None
        self._manifest: dict[str, Any] | None = None
        self._inference: WorldModelInference | None = None
        self._model_sha256: str | None = None
        self._cached_weights_sig: tuple[int, int] | None = None

    @property
    def incident_adapter(self) -> Any:
        """Lazy load PredictiveIncidentAdapter to prevent circular imports."""
        if self._incident_adapter is None:
            from ..predictive_integration import PredictiveIncidentAdapter

            self._incident_adapter = PredictiveIncidentAdapter()
        return self._incident_adapter

    # -----------------------------------------------------------------------
    # Model Lifecycle
    # -----------------------------------------------------------------------

    def _ensure_model_loaded(self) -> WorldModelInference:
        """Load and cache the World Model if not already active."""
        if self._inference is not None:
            return self._inference

        weights_file = self.model_dir / "best_model.pt"
        if not weights_file.exists():
            raise MissingModelCheckpointError(
                f"Production World Model checkpoint not found at: {weights_file}",
                details={"model_dir": str(self.model_dir), "weights_file": str(weights_file)},
            )

        try:
            self._model_sha256 = hashlib.sha256(weights_file.read_bytes()).hexdigest()
            model, config, manifest = load_world_model_checkpoint(
                self.model_dir, device=self.device
            )
            self._model = model
            self._config = config
            self._manifest = manifest
            self._inference = WorldModelInference(
                model=model, device=self.device, schema_version=STATE_SCHEMA_VERSION
            )
            logger.info(
                "Successfully loaded World Model checkpoint from %s (SHA-256: %s)",
                self.model_dir,
                self._model_sha256[:12],
            )
            return self._inference
        except Exception as exc:
            if isinstance(exc, MissingModelCheckpointError):
                raise
            raise MissingModelCheckpointError(
                f"Failed to load World Model checkpoint from {self.model_dir}: {exc}",
                details={"model_dir": str(self.model_dir), "error": str(exc)},
            ) from exc

    def get_model_info(self) -> dict[str, Any]:
        """Return metadata about the loaded or configured World Model."""
        weights_file = self.model_dir / "best_model.pt"
        checkpoint_exists = weights_file.exists()
        if checkpoint_exists:
            st = weights_file.stat()
            sig = (int(st.st_mtime_ns), int(st.st_size))
            if self._model_sha256 is None or self._cached_weights_sig != sig:
                self._model_sha256 = hashlib.sha256(weights_file.read_bytes()).hexdigest()
                self._cached_weights_sig = sig
            sha256 = self._model_sha256
        else:
            sha256 = None

        model_type = "StateResidualDynamicsModel"
        if self._manifest:
            model_type = self._manifest.get("model_type", model_type)
        elif self._config:
            model_type = self._config.get("model_type", model_type)

        return {
            "model_type": model_type,
            "checkpoint_directory": str(self.model_dir),
            "checkpoint_exists": checkpoint_exists,
            "weights_file": str(weights_file),
            "sha256": sha256,
            "state_feature_dim": STATE_FEATURE_DIM,
            "canonical_flow_feature_dim": CANONICAL_FEATURE_DIM,
            "state_schema_version": STATE_SCHEMA_VERSION,
            "supported_horizons": [1, 3, 5],
            "device": self.device,
            "safe_mode": True,
        }

    # -----------------------------------------------------------------------
    # Core End-to-End Pipeline Execution
    # -----------------------------------------------------------------------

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
        """Execute predictive analysis from an encoded 280-D Network State vector.

        Stages:
            WorldModelInference -> PredictiveRiskEstimator -> AttackStageMapper
            -> State Delta Attribution -> PredictiveTriggerGate -> PredictiveIncidentAdapter
        """
        inference = self._ensure_model_loaded()

        # Validate state shape and values
        s_t = np.asarray(current_state, dtype=np.float32)
        if s_t.ndim != 1 or s_t.shape[0] != STATE_FEATURE_DIM:
            raise InvalidStateDimensionError(
                f"State vector dimension mismatch: expected ({STATE_FEATURE_DIM},), got {s_t.shape}",
                details={"expected_dim": STATE_FEATURE_DIM, "actual_shape": list(s_t.shape)},
            )
        if not np.all(np.isfinite(s_t)):
            raise InvalidStateDimensionError(
                "State vector contains non-finite values (NaN or Inf)",
                details={"nan_count": int(np.isnan(s_t).sum()), "inf_count": int(np.isinf(s_t).sum())},
            )

        horizon_list = [horizons] if isinstance(horizons, int) else list(horizons)
        if not horizon_list:
            horizon_list = [1]
        for k in horizon_list:
            if k < 1:
                raise ValueError(f"Forecast horizon k must be >= 1, got {k}")

        predicted_states: dict[int, np.ndarray] = {}
        predicted_deltas: dict[int, np.ndarray] = {}
        delta_times: dict[int, float] = {}
        horizon_estimates: dict[int, HorizonRiskEstimate] = {}
        stage_results: dict[int, StageMappingResult] = {}
        explanations: dict[int, ForecastExplanation] = {}

        # 1. Multi-horizon forecasting (batched forward pass) and per-horizon assessments
        sorted_horizons = sorted(horizon_list)
        dt_list = [float(delta_t * k) for k in sorted_horizons]
        batched_preds = inference.predict_horizons(s_t, sorted_horizons, delta_t=dt_list)

        for k, dt in zip(sorted_horizons, dt_list):
            delta_times[k] = dt

            # Stage 3: World Model Inference
            pred_res = batched_preds[k]
            pred_s = pred_res["predicted_state"]
            pred_d = pred_res["predicted_delta"]
            predicted_states[k] = pred_s
            predicted_deltas[k] = pred_d

            # Stage 4: Risk Estimation
            h_risk = self.risk_estimator.estimate_horizon_risk(
                current_state=s_t,
                predicted_state=pred_s,
                horizon=k,
                delta_t=dt,
            )
            horizon_estimates[k] = h_risk

            # Stage 5: Attack Stage Mapping
            stage_res = self.stage_mapper.map_stage(
                current_state=s_t,
                predicted_state=pred_s,
                horizon=k,
                risk_score=h_risk.risk_score,
            )
            stage_results[k] = stage_res

            # Stage 6: State Delta Attribution Explainability
            expl = explain_forecast(
                current_state=s_t,
                predicted_state=pred_s,
                horizon=k,
                top_k=top_k,
            )
            explanations[k] = expl

        # Multi-horizon trajectory vs single horizon
        risk_trajectory: RiskTrajectory | None = None
        if len(horizon_list) > 1:
            risk_trajectory = self.risk_estimator.estimate_trajectory_risk(
                current_state=s_t,
                predicted_states=predicted_states,
                delta_times=delta_times,
            )
            eval_risk_input: HorizonRiskEstimate | RiskTrajectory = risk_trajectory
            peak_k = risk_trajectory.peak_horizon
        else:
            eval_risk_input = horizon_estimates[horizon_list[0]]
            peak_k = horizon_list[0]

        peak_stage = stage_results[peak_k]
        peak_explanation = explanations[peak_k]
        peak_pred_state = predicted_states[peak_k]

        # Stage 7: Predictive Trigger Gate Evaluation
        trigger_decision = self.trigger_gate.evaluate(
            risk_score=eval_risk_input,
            asset_criticality=asset_criticality,
            action_safety=action_safety,
            predicted_stage=peak_stage,
            explanation=peak_explanation,
            risk_trajectory=risk_trajectory,
            metadata={"source": "PredictiveService", "peak_horizon": peak_k},
        )

        # Stage 8: Predictive Incident Adapter Handoff & Multi-Signal Correlation
        handoff_meta: dict[str, Any] = {
            "peak_horizon": peak_k,
            "asset_criticality": asset_criticality,
            "action_safety": action_safety,
        }
        if target_ip:
            try:
                from ..threat_intel.engine import correlation_engine
                h_res_map = {int(k): float(v.risk_score) for k, v in horizon_estimates.items()}
                src_meta = source_summary or {}
                corr_ts = float(src_meta.get("effective_timestamp") or time.time())
                assessment = correlation_engine.correlate_event(
                    target_ip=target_ip,
                    timestamp=corr_ts,
                    horizon_residuals=h_res_map,
                    aggregate_residual=float(horizon_estimates[peak_k].risk_score),
                    sentinel_detected=bool(trigger_decision.decision.value != "NO_TRIGGER"),
                    sentinel_rule_id=f"WM_PRED_{peak_stage.stage.value}",
                    sentinel_signature=f"PredictiveStage {peak_stage.stage.value}",
                    sentinel_confidence=float(peak_stage.confidence or 0.5),
                    metadata={"source": src_meta.get("source_type", "PredictiveService"), "peak_horizon": peak_k},
                )
                handoff_meta["correlation_case_id"] = assessment.case_id
                handoff_meta["correlation_category"] = assessment.category.value
            except Exception:
                pass

        handoff_result = self.incident_adapter.process_trigger_decision(
            decision=trigger_decision,
            target_ip=target_ip,
            explanation=peak_explanation,
            forecasted_state=peak_pred_state,
            metadata=handoff_meta,
        )

        # Build comprehensive structured response
        return self._format_pipeline_output(
            s_t=s_t,
            horizon_list=horizon_list,
            predicted_states=predicted_states,
            predicted_deltas=predicted_deltas,
            horizon_estimates=horizon_estimates,
            stage_results=stage_results,
            explanations=explanations,
            risk_trajectory=risk_trajectory,
            trigger_decision=trigger_decision,
            handoff_result=handoff_result,
            source_summary=source_summary,
        )

    # -----------------------------------------------------------------------
    # Ingestion Entry Points (PCAP, CSV, Single Flow, Direct State)
    # -----------------------------------------------------------------------

    def analyze_pcap(
        self,
        pcap_source: bytes | Path | str,
        horizons: list[int] | int = 1,
        delta_t: float = 1.0,
        asset_criticality: str = "MEDIUM",
        action_safety: str = "SAFE",
        target_ip: str | None = None,
        top_k: int = 5,
    ) -> dict[str, Any]:
        """Ingest raw PCAP file or byte buffer, extract flows, encode state, and analyze."""
        # Validation for bytes or file existence
        if isinstance(pcap_source, bytes):
            if len(pcap_source) == 0:
                raise CorruptedTelemetryError("Supplied PCAP byte buffer is empty (0 bytes)")
        else:
            pcap_path = Path(pcap_source)
            if not pcap_path.exists():
                raise FileNotFoundError(f"PCAP file not found: {pcap_path}")
            if pcap_path.stat().st_size == 0:
                raise CorruptedTelemetryError(f"PCAP file is empty: {pcap_path}")

        try:
            df = self.dataset_builder.from_pcap(pcap_source)
        except Exception as exc:
            logger.error("Failed to parse PCAP: %s", exc)
            raise CorruptedTelemetryError(
                f"Failed to decode flows from PCAP: {exc}",
                details={"error_type": type(exc).__name__, "message": str(exc)},
            ) from exc

        if len(df) == 0:
            raise InsufficientTelemetryError("No network flows could be reconstructed from PCAP")

        # Temporal windowing
        win_batch = self.dataset_builder.build_windows(df)
        if win_batch.num_windows == 0:
            raise InsufficientTelemetryError(
                f"Extracted {len(df)} flows, but could not construct a temporal observation window",
                details={"flow_count": len(df), "window_size": self.window_size},
            )

        # Network State Encoding
        state_batch = self.encoder.encode_batch(win_batch)
        s_t = state_batch.states[-1]  # Most recent network state

        source_meta = {
            "source_type": "PCAP",
            "total_flows": len(df),
            "total_windows": win_batch.num_windows,
            "window_size": self.window_size,
            "effective_timestamp": float(state_batch.timestamps[-1]),
        }

        return self.execute_from_state(
            current_state=s_t,
            horizons=horizons,
            delta_t=delta_t,
            asset_criticality=asset_criticality,
            action_safety=action_safety,
            target_ip=target_ip,
            top_k=top_k,
            source_summary=source_meta,
        )

    def analyze_csv(
        self,
        csv_source: bytes | Path | str | pd.DataFrame,
        horizons: list[int] | int = 1,
        delta_t: float = 1.0,
        asset_criticality: str = "MEDIUM",
        action_safety: str = "SAFE",
        target_ip: str | None = None,
        top_k: int = 5,
    ) -> dict[str, Any]:
        """Ingest NetFlow / CICFlowMeter CSV, encode state, and execute predictive analysis."""
        if isinstance(csv_source, bytes):
            if len(csv_source) == 0:
                raise CorruptedTelemetryError("Supplied CSV byte buffer is empty (0 bytes)")
            try:
                df_raw = pd.read_csv(io.BytesIO(csv_source), low_memory=False)
            except Exception as exc:
                raise CorruptedTelemetryError(
                    f"Failed to parse CSV byte stream: {exc}",
                    details={"error": str(exc)},
                ) from exc
        elif isinstance(csv_source, (Path, str)):
            p = Path(csv_source)
            if not p.exists():
                raise FileNotFoundError(f"CSV file not found: {p}")
            if p.stat().st_size == 0:
                raise CorruptedTelemetryError(f"CSV file is empty: {p}")
            try:
                df_raw = pd.read_csv(p, low_memory=False)
            except Exception as exc:
                raise CorruptedTelemetryError(
                    f"Failed to parse CSV file at {p}: {exc}",
                    details={"error": str(exc)},
                ) from exc
        elif isinstance(csv_source, pd.DataFrame):
            df_raw = csv_source
        else:
            raise UnsupportedTelemetryFormatError(
                f"Unsupported CSV source type: {type(csv_source)}"
            )

        if len(df_raw) == 0:
            raise InsufficientTelemetryError("CSV contains 0 flow records")

        try:
            df = self.dataset_builder.from_csv(df_raw)
        except Exception as exc:
            raise CorruptedTelemetryError(
                f"Failed to normalize CSV flows: {exc}",
                details={"error": str(exc)},
            ) from exc

        win_batch = self.dataset_builder.build_windows(df)
        if win_batch.num_windows == 0:
            raise InsufficientTelemetryError(
                f"Ingested {len(df)} flows, but could not construct a temporal observation window",
                details={"flow_count": len(df), "window_size": self.window_size},
            )

        state_batch = self.encoder.encode_batch(win_batch)
        s_t = state_batch.states[-1]

        source_meta = {
            "source_type": "CSV",
            "total_flows": len(df),
            "total_windows": win_batch.num_windows,
            "window_size": self.window_size,
            "effective_timestamp": float(state_batch.timestamps[-1]),
        }

        return self.execute_from_state(
            current_state=s_t,
            horizons=horizons,
            delta_t=delta_t,
            asset_criticality=asset_criticality,
            action_safety=action_safety,
            target_ip=target_ip,
            top_k=top_k,
            source_summary=source_meta,
        )

    def analyze_flow(
        self,
        flow_vector: np.ndarray | list[float],
        horizons: list[int] | int = 1,
        delta_t: float = 1.0,
        asset_criticality: str = "MEDIUM",
        action_safety: str = "SAFE",
        target_ip: str | None = None,
        top_k: int = 5,
    ) -> dict[str, Any]:
        """Execute predictive analysis from a single 78-D canonical flow feature vector."""
        vec = np.asarray(flow_vector, dtype=np.float32)
        if vec.ndim != 1 or vec.shape[0] != CANONICAL_FEATURE_DIM:
            raise InvalidStateDimensionError(
                f"Flow vector dimension mismatch: expected ({CANONICAL_FEATURE_DIM},), got {vec.shape}",
                details={"expected_dim": CANONICAL_FEATURE_DIM, "actual_shape": list(vec.shape)},
            )
        if not np.all(np.isfinite(vec)):
            raise InvalidStateDimensionError("Flow vector contains non-finite values (NaN or Inf)")

        # Construct padded window [T=20, F=78] with flow placed at the end
        win_matrix = np.zeros((self.window_size, CANONICAL_FEATURE_DIM), dtype=np.float32)
        win_matrix[-1] = vec

        net_state = self.encoder.encode_window(win_matrix)
        source_meta = {
            "source_type": "SINGLE_FLOW",
            "flow_dimension": CANONICAL_FEATURE_DIM,
            "window_size": self.window_size,
        }

        return self.execute_from_state(
            current_state=net_state.state_vector,
            horizons=horizons,
            delta_t=delta_t,
            asset_criticality=asset_criticality,
            action_safety=action_safety,
            target_ip=target_ip,
            top_k=top_k,
            source_summary=source_meta,
        )

    # -----------------------------------------------------------------------
    # Granular Step Endpoints
    # -----------------------------------------------------------------------

    def forecast_only(
        self,
        current_state: np.ndarray | list[float],
        horizon: int = 1,
        delta_t: float = 1.0,
    ) -> dict[str, Any]:
        """Focused forecast: S_t -> S_hat_{t+k} and Delta S."""
        inference = self._ensure_model_loaded()
        s_t = np.asarray(current_state, dtype=np.float32)
        if s_t.ndim != 1 or s_t.shape[0] != STATE_FEATURE_DIM:
            raise InvalidStateDimensionError(f"Expected state dimension {STATE_FEATURE_DIM}, got {s_t.shape}")
        if not np.all(np.isfinite(s_t)):
            raise InvalidStateDimensionError("State vector contains non-finite values")

        res = inference.predict(s_t, horizon=horizon, delta_t=delta_t)
        return {
            "horizon": horizon,
            "delta_t": delta_t,
            "current_state_norm": float(np.linalg.norm(s_t)),
            "predicted_state": res["predicted_state"].tolist(),
            "predicted_delta": res["predicted_delta"].tolist(),
            "predicted_state_norm": float(np.linalg.norm(res["predicted_state"])),
            "predicted_delta_norm": float(np.linalg.norm(res["predicted_delta"])),
            "model_type": self.get_model_info()["model_type"],
            "sha256": self.get_model_info()["sha256"],
        }

    def estimate_risk_only(
        self,
        current_state: np.ndarray | list[float],
        predicted_state: np.ndarray | list[float],
        horizon: int = 1,
        delta_t: float = 1.0,
    ) -> dict[str, Any]:
        """Focused risk estimation between S_t and S_hat_{t+k}."""
        cur = np.asarray(current_state, dtype=np.float32)
        pred = np.asarray(predicted_state, dtype=np.float32)
        h_risk = self.risk_estimator.estimate_horizon_risk(
            current_state=cur, predicted_state=pred, horizon=horizon, delta_t=delta_t
        )
        return {
            "horizon": h_risk.horizon,
            "delta_t": h_risk.delta_t,
            "risk_score": float(h_risk.risk_score),
            "infiltration_score": float(h_risk.infiltration_score),
            "confidence": h_risk.confidence,
            "state_change": asdict(h_risk.state_change),
        }

    def map_stage_only(
        self,
        current_state: np.ndarray | list[float],
        predicted_state: np.ndarray | list[float],
        horizon: int = 1,
        risk_score: float | None = None,
    ) -> dict[str, Any]:
        """Focused attack stage mapping."""
        cur = np.asarray(current_state, dtype=np.float32)
        pred = np.asarray(predicted_state, dtype=np.float32)
        stage_res = self.stage_mapper.map_stage(
            current_state=cur, predicted_state=pred, horizon=horizon, risk_score=risk_score
        )
        return {
            "stage": stage_res.stage.value,
            "confidence": stage_res.confidence,
            "mitre_technique": stage_res.mitre_technique,
            "supporting_features": stage_res.supporting_features,
            "supporting_groups": stage_res.supporting_groups,
            "evidence": stage_res.evidence,
            "horizon": stage_res.horizon,
        }

    def explain_only(
        self,
        current_state: np.ndarray | list[float],
        predicted_state: np.ndarray | list[float],
        horizon: int = 1,
        top_k: int = 5,
    ) -> dict[str, Any]:
        """Focused State Delta Attribution explainability."""
        cur = np.asarray(current_state, dtype=np.float32)
        pred = np.asarray(predicted_state, dtype=np.float32)
        expl = explain_forecast(cur, pred, horizon=horizon, top_k=top_k)
        return {
            "explanation_method": expl.explanation_method,
            "horizon": expl.horizon,
            "total_drift_magnitude": float(expl.total_drift_magnitude),
            "summary_text": expl.summary_text,
            "top_features": [asdict(f) for f in expl.top_features],
            "group_attributions": [asdict(g) for g in expl.group_attributions],
        }

    # -----------------------------------------------------------------------
    # Output Serialization Helper
    # -----------------------------------------------------------------------

    def _format_pipeline_output(
        self,
        s_t: np.ndarray,
        horizon_list: list[int],
        predicted_states: dict[int, np.ndarray],
        predicted_deltas: dict[int, np.ndarray],
        horizon_estimates: dict[int, HorizonRiskEstimate],
        stage_results: dict[int, StageMappingResult],
        explanations: dict[int, ForecastExplanation],
        risk_trajectory: RiskTrajectory | None,
        trigger_decision: TriggerDecision,
        handoff_result: PredictiveIntegrationResult,
        source_summary: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """Build a strictly JSON-serializable dictionary with zero simulated fields."""
        model_meta = self.get_model_info()

        forecast_items: list[dict[str, Any]] = []
        for k in sorted(horizon_list):
            h_risk = horizon_estimates[k]
            st_res = stage_results[k]
            expl = explanations[k]
            pred_s = predicted_states[k]
            pred_d = predicted_deltas[k]

            forecast_items.append({
                "horizon": k,
                "delta_t": h_risk.delta_t,
                "predicted_state_norm": float(np.linalg.norm(pred_s)),
                "predicted_delta_norm": float(np.linalg.norm(pred_d)),
                "risk_estimate": {
                    "risk_score": float(h_risk.risk_score),
                    "infiltration_score": float(h_risk.infiltration_score),
                    "confidence": h_risk.confidence,
                    "state_change": asdict(h_risk.state_change),
                },
                "attack_stage": {
                    "stage": st_res.stage.value,
                    "confidence": st_res.confidence,
                    "mitre_technique": st_res.mitre_technique,
                    "supporting_features": st_res.supporting_features,
                    "supporting_groups": st_res.supporting_groups,
                    "evidence": st_res.evidence,
                },
                "explanation": {
                    "explanation_method": expl.explanation_method,
                    "summary_text": expl.summary_text,
                    "total_drift_magnitude": float(expl.total_drift_magnitude),
                    "top_features": [asdict(f) for f in expl.top_features],
                    "group_attributions": [asdict(g) for g in expl.group_attributions],
                },
            })

        trajectory_summary: dict[str, Any] | None = None
        if risk_trajectory is not None:
            trajectory_summary = {
                "aggregate_risk": float(risk_trajectory.aggregate_risk),
                "aggregate_infiltration": float(risk_trajectory.aggregate_infiltration),
                "peak_horizon": risk_trajectory.peak_horizon,
                "is_escalating": risk_trajectory.is_escalating,
            }

        return {
            "status": "SUCCESS",
            "model_identity": {
                "model_type": model_meta["model_type"],
                "checkpoint": model_meta["checkpoint_directory"],
                "sha256": model_meta["sha256"],
                "schema_version": model_meta["state_schema_version"],
            },
            "source_summary": source_summary or {"source_type": "DIRECT_STATE"},
            "current_state_summary": {
                "dimension": STATE_FEATURE_DIM,
                "norm": float(np.linalg.norm(s_t)),
            },
            "forecast_horizons": forecast_items,
            "trajectory_summary": trajectory_summary,
            "trigger_decision": trigger_decision.to_dict(),
            "incident_handoff": handoff_result.to_dict(),
        }


# Global singleton instance for easy import across API routes
predictive_service = PredictiveService()
