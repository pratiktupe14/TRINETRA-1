"""Owned application health assessment (Phase 9.4 Section 11).

Strictly read-only health states for explicitly selected applications & TRINETRA-owned
harmless fixtures. Zero auto-restarts or arbitrary external HTTP requests.
"""

from __future__ import annotations

import time
from typing import Any

from shield_rca.v3.endpoint_intelligence.models import AppHealthState


def assess_application_health(
    *,
    endpoint_ref: str,
    app_name: str,
    is_running: bool | None,
    cpu_percent: float | None = None,
    memory_mb: float | None = None,
    recent_crashes: int = 0,
    responsive: bool | None = True,
) -> dict[str, Any]:
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if is_running is None:
        state = AppHealthState.INSUFFICIENT_EVIDENCE.value
    elif not is_running:
        state = AppHealthState.UNAVAILABLE.value
    elif responsive is False:
        state = AppHealthState.UNRESPONSIVE.value
    elif recent_crashes >= 2 or (cpu_percent is not None and cpu_percent >= 90.0):
        state = AppHealthState.DEGRADED.value
    else:
        state = AppHealthState.HEALTHY.value
    return {
        "endpoint_ref": endpoint_ref,
        "observed_at": now,
        "app_name": app_name,
        "health_state": state,
        "cpu_percent": cpu_percent,
        "memory_mb": memory_mb,
        "details": {
            "is_running": is_running,
            "responsive": responsive,
            "recent_crashes": recent_crashes,
            "auto_restart_enabled": False,
        },
    }
