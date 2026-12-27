"""Event models for TRINETRA Live Network Monitoring & CyberHeal Lifecycle Streaming."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class MonitoringEventType(str, Enum):
    """Standardized event types emitted by streaming and CyberHeal engines."""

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
    WS_HEARTBEAT = "WS_HEARTBEAT"

    # Phase 4.2 CyberHeal Lifecycle Events
    INCIDENT_CREATED = "INCIDENT_CREATED"
    INCIDENT_STATUS_CHANGED = "INCIDENT_STATUS_CHANGED"
    EVIDENCE_UPDATED = "EVIDENCE_UPDATED"
    AGENT_EXECUTION_STARTED = "AGENT_EXECUTION_STARTED"
    AGENT_EXECUTION_COMPLETED = "AGENT_EXECUTION_COMPLETED"
    AGENT_EXECUTION_FAILED = "AGENT_EXECUTION_FAILED"
    PROPOSAL_CREATED = "PROPOSAL_CREATED"
    GUARDIAN_DECISION = "GUARDIAN_DECISION"
    APPROVAL_REQUESTED = "APPROVAL_REQUESTED"
    APPROVAL_COMPLETED = "APPROVAL_COMPLETED"
    SIMULATION_STARTED = "SIMULATION_STARTED"
    SIMULATION_COMPLETED = "SIMULATION_COMPLETED"
    VERIFICATION_COMPLETED = "VERIFICATION_COMPLETED"
    ROLLBACK_COMPLETED = "ROLLBACK_COMPLETED"


@dataclass(slots=True)
class MonitoringEvent:
    """Production event container for real-time monitoring and CyberHeal messages."""

    event_type: MonitoringEventType
    data: dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    severity: str = "INFO"  # INFO, WARNING, HIGH, CRITICAL
    event_id: str = field(default_factory=lambda: f"WS-{uuid.uuid4().hex[:12].upper()}")
    schema_version: str = "6.6.0"
    session_id: str | None = None
    seq: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Convert event to a pure JSON-serializable dictionary."""
        return {
            "event_id": self.event_id,
            "schema_version": self.schema_version,
            "session_id": self.session_id,
            "seq": int(self.seq),
            "event_type": self.event_type.value,
            "timestamp": float(self.timestamp),
            "severity": self.severity,
            "data": self.data,
        }
