"""Guardian-isolated Detection -> CyberHeal advisory context bridge (Phase 9.3).

Reuses existing CyberHeal orchestration context (ZERO duplicate agents, ZERO writes to
operational cyberheal.db, ZERO auto-execution or kill_process invocation).
"""

from __future__ import annotations

import hashlib
import time
from typing import Any

from shield_rca.v3.detection_engineering.repository import DetectionRepository


def build_detection_bridge_packet(
    repo: DetectionRepository,
    *,
    alert_id: str,
    target_agent_context: str = "ThreatIntelAgent",
) -> dict[str, Any]:
    alert = repo.get_alert(alert_id)
    if not alert:
        raise KeyError(f"Alert not found: {alert_id}")
    raw_key = f"{alert_id}|{alert['rule_id']}|{target_agent_context}"
    pid = "det_" + hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:16]
    packet = {
        "packet_id": pid,
        "alert_id": alert_id,
        "rule_id": alert["rule_id"],
        "rule_title": alert["rule_title"],
        "source_id": alert["source_id"],
        "rule_format": alert["rule_format"],
        "severity": alert["severity"],
        "confidence": alert["confidence"],
        "host": alert["host"],
        "scenario_id": alert["scenario_id"],
        "attack_techniques": alert["attack_techniques"],
        "target_agent_context": target_agent_context,
        "human_review_recommended": True,
        "remediation_authorized": False,
        "host_execution_enabled": False,
        "kill_process_suppressed": True,
        "automatic_blocking_enabled": False,
        "automatic_quarantine_enabled": False,
        "safe_mode": True,
        "guardian_required": True,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    repo.save_cyberheal_packet(packet)
    return packet
