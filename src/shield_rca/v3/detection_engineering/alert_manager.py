"""Alert deduplication, suppression matching & lifecycle state transitions (Phase 9.3)."""

from __future__ import annotations

import fnmatch
import hashlib
import time
from typing import Any

from shield_rca.v3.detection_engineering.models import ALLOWED_ALERT_TRANSITIONS, AlertState
from shield_rca.v3.detection_engineering.repository import DetectionRepository


def compute_alert_fingerprint(rule_id: str, event_id: str, host: str) -> str:
    return hashlib.sha256(f"{rule_id}|{event_id}|{host}".encode("utf-8")).hexdigest()


def matches_suppression(suppressions: list[dict[str, Any]], rule_id: str, host: str) -> dict[str, Any] | None:
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for s in suppressions:
        if not s.get("active", 1):
            continue
        exp = s.get("expires_at")
        if exp and exp < now:
            continue
        if s.get("rule_id") == rule_id and fnmatch.fnmatch(host.lower(), str(s.get("host_pattern", "*")).lower()):
            return s
    return None


def transition_alert(
    repo: DetectionRepository,
    *,
    alert_id: str,
    target_state: str,
    actor: str = "operator",
    rationale: str = "",
) -> dict[str, Any]:
    alert = repo.get_alert(alert_id)
    if not alert:
        raise KeyError(f"Alert not found: {alert_id}")
    cur = AlertState(alert["state"])
    try:
        tgt = AlertState(target_state.upper())
    except ValueError as exc:
        raise ValueError(f"Unknown alert state: {target_state}") from exc
    if tgt == cur:
        return alert
    if tgt not in ALLOWED_ALERT_TRANSITIONS.get(cur, set()):
        raise ValueError(f"Illegal transition {cur.value} -> {tgt.value}")
    if not rationale.strip():
        raise ValueError("Operator rationale is required for alert state transitions.")
    repo.update_alert_state(alert_id, cur.value, tgt.value, actor, rationale.strip()[:500])
    updated = repo.get_alert(alert_id)
    assert updated is not None
    return updated


def create_suppression(
    repo: DetectionRepository,
    *,
    rule_id: str,
    host_pattern: str = "*",
    reason: str,
    created_by: str = "operator",
    expires_at: str | None = None,
) -> dict[str, Any]:
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    sid = "sup_" + hashlib.sha256(f"{rule_id}|{host_pattern}|{now}|{reason}".encode()).hexdigest()[:12]
    rec = {
        "suppression_id": sid,
        "rule_id": rule_id.strip(),
        "host_pattern": host_pattern.strip() or "*",
        "reason": reason.strip()[:300],
        "created_by": created_by,
        "created_at": now,
        "expires_at": expires_at,
        "active": 1,
    }
    repo.add_suppression(rec)
    return rec
