"""Network & Endpoint Evidence Correlation Layer (Phase 7.1).

Strictly distinguishes OBSERVED_RELATIONSHIP, STATISTICAL_ASSOCIATION,
SUSPECTED_RELATIONSHIP, and CONFIRMED_CAUSAL. Never auto-authorizes remediation.
"""

from __future__ import annotations

import time
import uuid
from typing import Any


class NetworkEndpointCorrelator:
    """Correlates local endpoint PIDs/sockets/FIM events with network telemetry."""

    def correlate(
        self,
        *,
        device_id: str,
        processes: list[dict[str, Any]],
        connections: list[dict[str, Any]],
        fim_events: list[dict[str, Any]] | None = None,
        anomalies: list[dict[str, Any]] | None = None,
        max_age_s: float = 300.0,
    ) -> dict[str, Any]:
        now = time.time()
        proc_by_pid = {int(p["pid"]): p for p in processes if p.get("pid") is not None}
        links: list[dict[str, Any]] = []
        for conn in connections:
            ts = float(conn.get("observed_ts") or now)
            if (now - ts) > max_age_s:
                continue
            pid = conn.get("pid")
            if pid is not None and int(pid) in proc_by_pid:
                p = proc_by_pid[int(pid)]
                links.append({
                    "link_id": f"CORR-{uuid.uuid4().hex[:8].upper()}",
                    "device_id": device_id,
                    "relationship_type": "OBSERVED_RELATIONSHIP",
                    "pid": int(pid),
                    "process_name": p.get("name"),
                    "protocol": conn.get("protocol"),
                    "local_port": conn.get("local_port"),
                    "remote_ip": conn.get("remote_ip"),
                    "remote_port": conn.get("remote_port"),
                    "state": conn.get("state"),
                    "auto_remediation_authorized": False,
                    "observed_ts": ts,
                })

        assoc_notes: list[dict[str, Any]] = []
        if fim_events and anomalies:
            assoc_notes.append({
                "relationship_type": "STATISTICAL_ASSOCIATION",
                "summary": f"{len(fim_events)} FIM event(s) co-occurred with {len(anomalies)} endpoint anomaly observation(s).",
                "causal_proof": False,
            })

        return {
            "device_id": device_id,
            "generated_at_ts": now,
            "observed_process_connection_links": links[:200],
            "associations": assoc_notes,
            "total_links": len(links),
            "remediation_authorized": False,
        }
