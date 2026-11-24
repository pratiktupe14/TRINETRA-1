"""Event models for TRINETRA Live Network Monitoring & Streaming.

Defines standardized, JSON-serializable event structures broadcast via WebSockets
and internal event busses during real-time network observation.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class MonitoringEventType(str, Enum):
    """Standardized event types emitted by the streaming engine."""

    MONITORING_STARTED = "MONITORING_STARTED"
    MONITORING_STOPPED = "MONITORING_STOPPED"
    MONITORING_PAUSED = "MONITORING_PAUSED"
    MONITORING_RESUMED = "MONITORING_RESUMED"
    FLOW_STATS_UPDATE = "FLOW_STATS_UPDATE"
    WINDOW_COMPLETED = "WINDOW_COMPLETED"
    PREDICTION_GENERATED = "PREDICTION_GENERATED"
    RISK_LEVEL_CHANGED = "RISK_LEVEL_CHANGED"
    ATTACK_STAGE_CHANGED = "ATTACK_STAGE_CHANGED"
    TRIGGER_DECISION = "TRIGGER_DECISION"
    CAPTURE_HEALTH = "CAPTURE_HEALTH"
    ERROR_ALERT = "ERROR_ALERT"


@dataclass(slots=True)
class MonitoringEvent:
    """Production event container for real-time monitoring messages."""

    event_type: MonitoringEventType
    data: dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    severity: str = "INFO"  # INFO, WARNING, HIGH, CRITICAL

    def to_dict(self) -> dict[str, Any]:
        """Convert event to a pure JSON-serializable dictionary."""
        return {
            "event_type": self.event_type.value,
            "timestamp": float(self.timestamp),
            "severity": self.severity,
            "data": self.data,
        }

