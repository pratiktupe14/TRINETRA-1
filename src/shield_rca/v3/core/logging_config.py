"""Structured logging & ring-buffer event store with secret redaction (Phase 9.0B)."""

from __future__ import annotations

import collections
import threading
import time
from typing import Any

from shield_rca.v3.core.config import redact_sensitive_mapping


class V3EventLogger:
    """Thread-safe bounded in-memory structured event log (never logs secrets)."""

    def __init__(self, max_events: int = 200):
        self._lock = threading.Lock()
        self._events: collections.deque[dict[str, Any]] = collections.deque(maxlen=max_events)

    def emit(
        self,
        *,
        severity: str,
        component: str,
        event_type: str,
        status: str,
        message: str = "",
        correlation_id: str | None = None,
        job_id: str | None = None,
        duration_ms: float | None = None,
        error_class: str | None = None,
        resource_decision: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        evt = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "severity": severity.upper(),
            "component": component,
            "event_type": event_type,
            "status": status,
            "message": message[:500],
            "correlation_id": correlation_id,
            "job_id": job_id,
            "duration_ms": round(duration_ms, 2) if duration_ms is not None else None,
            "error_class": error_class,
            "resource_decision": resource_decision,
            "details": redact_sensitive_mapping(details or {}),
        }
        with self._lock:
            self._events.appendleft(evt)
        return evt

    def recent(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._events)[: max(1, min(limit, 200))]
