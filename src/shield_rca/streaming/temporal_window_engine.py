"""Real-Time Continuous Temporal Window Engine.

Accumulates completed flow feature vectors, maintains a sliding observation buffer,
and transforms historical observation windows [T=20, F=78] into standardized 280-D
Network State representations (S_t in R^280) ready for the PredictiveService.
"""

from __future__ import annotations

import collections
import hashlib
import logging
import threading
from typing import Any

import numpy as np

from ..network_state.state_encoder import NetworkState, NetworkStateEncoder
from ..telemetry.feature_schema import CANONICAL_FEATURE_DIM
from .realtime_flow_aggregator import CompletedFlow

logger = logging.getLogger(__name__)


class TemporalWindowEngine:
    """Continuous temporal window generator with sliding strides and deduplication."""

    def __init__(
        self,
        window_size: int = 20,
        stride: int = 1,
        min_points_per_window: int = 1,
        deduplicate: bool = True,
    ) -> None:
        self.window_size = max(2, int(window_size))
        self.stride = max(1, int(stride))
        self.min_points_per_window = max(1, int(min_points_per_window))
        self.deduplicate = deduplicate

        self.encoder = NetworkStateEncoder()
        self._buffer: collections.deque[CompletedFlow] = collections.deque(
            maxlen=max(200, self.window_size * 5)
        )
        self._flows_since_emit: int = 0
        self._windows_produced: int = 0
        self._duplicates_suppressed: int = 0
        self._last_window_hash: str | None = None
        self._lock = threading.Lock()

    def add_flow(self, flow: CompletedFlow) -> NetworkState | None:
        """Ingest a completed flow and emit an encoded NetworkState when stride criteria are met."""
        with self._lock:
            self._buffer.append(flow)
            self._flows_since_emit += 1

            # Emit a window once buffer has at least window_size and stride flows have elapsed
            if len(self._buffer) >= self.window_size and self._flows_since_emit >= self.stride:
                window_flows = list(self._buffer)[-self.window_size:]
                window_matrix = np.stack(
                    [f.canonical_vector for f in window_flows], axis=0
                )  # Shape: (window_size, 78)

                if self.deduplicate:
                    win_hash = hashlib.sha256(window_matrix.tobytes()).hexdigest()
                    if win_hash == self._last_window_hash:
                        self._duplicates_suppressed += 1
                        return None
                    self._last_window_hash = win_hash

                self._flows_since_emit = 0
                self._windows_produced += 1

                first_flow = window_flows[0]
                last_flow = window_flows[-1]

                net_state = self.encoder.encode_window(
                    window=window_matrix,
                    timestamp=last_flow.flow_end_time,
                    window_start=first_flow.flow_start_time,
                    window_end=last_flow.flow_end_time,
                    source_id=last_flow.flow_id,
                )
                return net_state

        return None

    def flush_partial_window(self) -> NetworkState | None:
        """Zero-pad and emit remaining flows as a partial window upon capture shutdown."""
        with self._lock:
            count = len(self._buffer)
            if count < self.min_points_per_window:
                return None

            window_flows = list(self._buffer)
            flow_matrix = np.stack([f.canonical_vector for f in window_flows], axis=0)

            # Pad front with zeros if shorter than window_size
            if count < self.window_size:
                pad_len = self.window_size - count
                padded = np.zeros((self.window_size, CANONICAL_FEATURE_DIM), dtype=np.float32)
                padded[pad_len:] = flow_matrix
                window_matrix = padded
            else:
                window_matrix = flow_matrix[-self.window_size:]

            self._windows_produced += 1
            first_flow = window_flows[0]
            last_flow = window_flows[-1]

            net_state = self.encoder.encode_window(
                window=window_matrix,
                timestamp=last_flow.flow_end_time,
                window_start=first_flow.flow_start_time,
                window_end=last_flow.flow_end_time,
                source_id=last_flow.flow_id,
            )
            return net_state

    # Alias for flushing pending partial windows
    flush_pending = flush_partial_window

    def reset(self) -> None:
        """Clear the window buffer and tracking counters."""
        with self._lock:
            self._buffer.clear()
            self._flows_since_emit = 0
            self._last_window_hash = None

    def get_stats(self) -> dict[str, Any]:
        """Return engine buffer metrics and window counts."""
        with self._lock:
            return {
                "buffered_flows": len(self._buffer),
                "window_size": self.window_size,
                "stride": self.stride,
                "windows_produced": self._windows_produced,
                "duplicates_suppressed": self._duplicates_suppressed,
            }

