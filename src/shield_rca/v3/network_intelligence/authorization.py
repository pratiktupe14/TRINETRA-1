"""Explicit network monitoring authorization manager (Phase 9.5).

Default posture: COLLECTION_DISABLED until an operator explicitly creates and activates
a scoped, time-bounded authorization. Zero implicit live packet capture.
"""

from __future__ import annotations

import hashlib
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from shield_rca.v3.network_intelligence.models import (
    ALLOWED_NET_AUTH_TRANSITIONS,
    AuthState,
    OperatingMode,
)
from shield_rca.v3.network_intelligence.storage import NetworkV3Repository

ALLOWED_METADATA_CATEGORIES = frozenset({
    "flow_metadata",
    "dns_aggregates",
    "device_inventory",
    "topology_edges",
    "health_metrics",
    "dataset_replay",
})


def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now_dt().strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(ts: str) -> datetime | None:
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def create_network_authorization(
    repo: NetworkV3Repository,
    *,
    operator: str,
    mode: str = OperatingMode.OFFLINE_DATASET.value,
    approved_source: str,
    scope: str,
    metadata_categories: list[str],
    purpose: str,
    expires_in_hours: int = 24,
) -> dict[str, Any]:
    valid_modes = {m.value for m in OperatingMode}
    if mode not in valid_modes:
        raise ValueError(f"Invalid operating mode '{mode}'. Allowed: {sorted(valid_modes)}")
    bad_cats = [c for c in metadata_categories if c not in ALLOWED_METADATA_CATEGORIES]
    if bad_cats:
        raise ValueError(f"Unsupported metadata categories: {bad_cats}")
    if not metadata_categories:
        raise ValueError("At least one metadata category must be explicitly approved.")
    if not approved_source.strip() or not scope.strip() or not purpose.strip():
        raise ValueError("approved_source, scope, and purpose are required.")

    now = _now_dt()
    ttl_h = max(1, min(int(expires_in_hours), 720))
    exp = (now + timedelta(hours=ttl_h)).strftime("%Y-%m-%dT%H:%M:%SZ")
    aid = "netauth_" + hashlib.sha256(
        f"{operator}|{mode}|{approved_source}|{now.isoformat()}|{time.perf_counter_ns()}".encode("utf-8")
    ).hexdigest()[:12]

    rec: dict[str, Any] = {
        "authorization_id": aid,
        "operator": operator,
        "mode": mode,
        "approved_source": approved_source.strip()[:120],
        "scope": scope.strip()[:160],
        "metadata_categories": sorted(set(metadata_categories)),
        "purpose": purpose.strip()[:300],
        "state": AuthState.DRAFT.value,
        "created_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_at": exp,
        "revoked_at": None,
        "stop_reason": None,
        "updated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    repo.save_authorization(rec)
    repo.record_audit("NET_AUTH_CREATED", operator, f"Created {aid} ({mode}) for {approved_source}", {"authorization_id": aid, "mode": mode})
    return rec


def transition_network_authorization(
    repo: NetworkV3Repository,
    *,
    authorization_id: str,
    target_state: str,
    operator: str,
    rationale: str = "",
) -> dict[str, Any]:
    rec = repo.get_authorization(authorization_id)
    if not rec:
        raise KeyError(f"Authorization not found: {authorization_id}")
    try:
        current = AuthState(rec["state"])
        target = AuthState(target_state.strip().upper())
    except ValueError as exc:
        raise ValueError(f"Invalid authorization state transition target: {target_state}") from exc

    if target not in ALLOWED_NET_AUTH_TRANSITIONS[current]:
        raise ValueError(f"Transition {current.value} -> {target.value} is not allowed.")

    now_iso = _now_iso()
    rec["state"] = target.value
    rec["updated_at"] = now_iso
    if target in {AuthState.REVOKED, AuthState.EMERGENCY_STOPPED, AuthState.STOPPED, AuthState.EXPIRED}:
        rec["stop_reason"] = (rationale or target.value)[:250]
    if target == AuthState.REVOKED:
        rec["revoked_at"] = now_iso

    repo.save_authorization(rec)
    repo.record_audit(
        f"NET_AUTH_{target.value}",
        operator,
        f"{authorization_id}: {current.value} -> {target.value}",
        {"authorization_id": authorization_id, "rationale": rationale[:200]},
    )
    return rec


def check_source_authorized(
    repo: NetworkV3Repository,
    *,
    approved_source: str,
    category: str,
    now_dt: datetime | None = None,
) -> tuple[bool, str, dict[str, Any] | None]:
    now = now_dt or _now_dt()
    auths = repo.list_authorizations()
    saw_expired = False
    for rec in auths:
        if rec["approved_source"] != approved_source:
            continue
        if category not in rec.get("metadata_categories", []):
            continue
        state = rec["state"]
        if state == AuthState.ACTIVE.value:
            exp = _parse_iso(rec["expires_at"])
            if exp is not None and now >= exp:
                saw_expired = True
                rec["state"] = AuthState.EXPIRED.value
                rec["stop_reason"] = "TTL_EXPIRED"
                rec["updated_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
                repo.save_authorization(rec)
                repo.record_audit("NET_AUTH_EXPIRED", "system", f"Expired {rec['authorization_id']}")
                continue
            return True, "AUTHORIZED", rec
    if saw_expired:
        return False, "AUTHORIZATION_EXPIRED", None
    return False, "COLLECTION_DISABLED", None
