"""Inference API for the CyberHeal World Model.

Predicts future continuous Network State vectors without triggering agent actions or risk scores:
    predict(current_state, horizon, delta_t) -> predicted_future_state
"""

from __future__ import annotations

import logging
from typing import Any, Sequence

import numpy as np
import torch

from ..network_state.state_schema import STATE_FEATURE_DIM, STATE_SCHEMA_VERSION
from .model import StateResidualDynamicsModel

logger = logging.getLogger(__name__)


class WorldModelInference:
    """Inference wrapper for the trained World Model."""

    def __init__(
        self,
        model: StateResidualDynamicsModel,
        device: str = "cpu",
        schema_version: str = STATE_SCHEMA_VERSION,
    ) -> None:
        self.model = model
        self.device = device
        self.schema_version = schema_version
        self.model.to(self.device)
        self.model.eval()
        self._scalar_tensor_cache: dict[tuple[int, int, float], tuple[torch.Tensor, torch.Tensor]] = {}

    def _get_step_tensors(self, batch_size: int, horizon: int, delta_t: float) -> tuple[torch.Tensor, torch.Tensor]:
        key = (batch_size, int(horizon), float(delta_t))
        cached = self._scalar_tensor_cache.get(key)
        if cached is not None:
            return cached
        k_tensor = torch.full((batch_size,), horizon, dtype=torch.long, device=self.device)
        dt_tensor = torch.full((batch_size,), delta_t, dtype=torch.float32, device=self.device)
        if len(self._scalar_tensor_cache) < 64:
            self._scalar_tensor_cache[key] = (k_tensor, dt_tensor)
        return k_tensor, dt_tensor

    @torch.inference_mode()
    def predict(
        self,
        current_state: np.ndarray,
        horizon: int = 1,
        delta_t: float = 1.0,
    ) -> dict[str, Any]:
        """Predict future continuous state S_hat_{t+k}.

        Args:
            current_state: 1D array [280] or 2D array [N, 280].
            horizon: Integer future step k >= 1.
            delta_t: Elapsed wall-clock time in seconds >= 0.0.

        Returns:
            Dictionary containing 'predicted_state' (np.ndarray) and metadata.
        """
        if horizon < 1:
            raise ValueError(f"Horizon k must be >= 1, got {horizon}")
        if delta_t < 0.0:
            raise ValueError(f"Elapsed time delta_t must be >= 0.0, got {delta_t}")

        is_1d = current_state.ndim == 1
        arr = np.ascontiguousarray(np.atleast_2d(current_state), dtype=np.float32)

        if arr.shape[1] != STATE_FEATURE_DIM:
            raise ValueError(
                f"State dimension mismatch: expected {STATE_FEATURE_DIM}, got {arr.shape[1]}"
            )
        if not np.all(np.isfinite(arr)):
            raise ValueError("Input state contains non-finite values (NaN or Inf)")

        N = len(arr)
        x_tensor = torch.from_numpy(arr)
        if x_tensor.device.type != str(self.device).split(":")[0]:
            x_tensor = x_tensor.to(self.device)
        k_tensor, dt_tensor = self._get_step_tensors(N, horizon, delta_t)

        pred_tensor, delta_tensor = self.model(x_tensor, k_tensor, dt_tensor, return_delta=True)

        pred_np = pred_tensor.detach().cpu().numpy().astype(np.float32, copy=False)
        delta_np = delta_tensor.detach().cpu().numpy().astype(np.float32, copy=False)

        output_state = pred_np[0] if is_1d else pred_np
        output_delta = delta_np[0] if is_1d else delta_np

        return {
            "predicted_state": output_state,
            "predicted_delta": output_delta,
            "horizon": horizon,
            "delta_t": delta_t,
            "schema_version": self.schema_version,
            "state_dim": STATE_FEATURE_DIM,
        }

    @torch.inference_mode()
    def predict_horizons(
        self,
        current_state: np.ndarray,
        horizons: Sequence[int],
        delta_t: float | Sequence[float] = 1.0,
    ) -> dict[int, dict[str, Any]]:
        """Predict multiple horizons for a single 1D [280] state in one batched forward pass."""
        s_t = np.ascontiguousarray(current_state, dtype=np.float32)
        if s_t.ndim != 1 or s_t.shape[0] != STATE_FEATURE_DIM:
            raise ValueError(
                f"predict_horizons expects 1D state [{STATE_FEATURE_DIM}], got shape {s_t.shape}"
            )
        if not np.all(np.isfinite(s_t)):
            raise ValueError("Input state contains non-finite values (NaN or Inf)")

        horizon_list = [int(h) for h in horizons]
        if not horizon_list:
            return {}
        for h in horizon_list:
            if h < 1:
                raise ValueError(f"Horizon k must be >= 1, got {h}")

        if isinstance(delta_t, (int, float)):
            dt_list = [float(delta_t) * k for k in horizon_list]
        else:
            dt_list = [float(dt) for dt in delta_t]
            if len(dt_list) != len(horizon_list):
                raise ValueError("Length of delta_t sequence must match horizons")
        for dt in dt_list:
            if dt < 0.0:
                raise ValueError(f"Elapsed time delta_t must be >= 0.0, got {dt}")

        H = len(horizon_list)
        if H == 1:
            k0, dt0 = horizon_list[0], dt_list[0]
            return {k0: self.predict(s_t, horizon=k0, delta_t=dt0)}

        x_tensor = torch.from_numpy(s_t).unsqueeze(0).expand(H, STATE_FEATURE_DIM)
        if x_tensor.device.type != str(self.device).split(":")[0]:
            x_tensor = x_tensor.to(self.device)
        k_tensor = torch.tensor(horizon_list, dtype=torch.long, device=self.device)
        dt_tensor = torch.tensor(dt_list, dtype=torch.float32, device=self.device)

        pred_tensor, delta_tensor = self.model(x_tensor, k_tensor, dt_tensor, return_delta=True)
        pred_np = pred_tensor.detach().cpu().numpy().astype(np.float32, copy=False)
        delta_np = delta_tensor.detach().cpu().numpy().astype(np.float32, copy=False)

        results: dict[int, dict[str, Any]] = {}
        for idx, (k, dt) in enumerate(zip(horizon_list, dt_list)):
            results[k] = {
                "predicted_state": pred_np[idx],
                "predicted_delta": delta_np[idx],
                "horizon": k,
                "delta_t": dt,
                "schema_version": self.schema_version,
                "state_dim": STATE_FEATURE_DIM,
            }
        return results
