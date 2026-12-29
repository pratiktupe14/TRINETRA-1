"""Explicit endpoint telemetry authorization manager (Phase 9.4 Section 06).

Default posture: COLLECTION_DISABLED until an operator explicitly creates, approves,
and activates a scoped, time-bounded authorization.
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from shield_rca.v3.endpoint_intelligence.models import (
    ALL_COLLECTOR_CATEGORIES,
    ALLOWED_AUTH_TRANSITIONS,
    AuthorizationState,
)
from shield_rca.v3.endpoint_intelligence.storage import EndpointV3Repository


def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now_dt().strftime("%Y-%m-%dT%H:%M:%SZ")


def create_authorization(
    repo: EndpointV3Repository,
    *,
    endpoint_ref: str,
    operator: str,
    allowed_collectors: list[str],
    authorized_dirs: list[str] | None = None,
    purpose: str,
    collection_interval_s: int = 15,
    retention_days: int = 30,
    expires_in_hours: int = 24,
) -> dict[str, Any]:
    invalid = [c for c in allowed_collectors if c not in ALL_COLLECTOR_CATEGORIES]
    if invalid:
        raise ValueError(f"Unknown collector categories: {invalid}")
    if not allowed_collectors:
        raise ValueError("At least one collector category must be explicitly consented.")
    now = _now_dt()
    exp = (now + timedelta(hours=max(1, min(expires_in_hours, 720)))).strftime("%Y-%m-%dT%H:%M:%SZ")
    aid = "auth_" + hashlib.sha256(f"{endpoint_ref}|{operator}|{now.isoformat()}|{time.perf_counter_ns()}".encode()).hexdigest()[:12]
    rec = {
        "authorization_id": aid,
        "endpoint_ref": endpoint_ref,
        "operator": operator,
        "allowed_collectors": sorted(set(allowed_collectors)),
        "authorized_dirs": list(authorized_dirs or []),
        "purpose": purpose.strip()[:300],
        "collection_interval_s": max(5, min(int(collection_interval_s), 3600)),
        "retention_days": max(1, min(int(retention_days), 365)),
        "state": AuthorizationState.DRAFT.value,
        "created_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_at": exp,
        "revoked_at": None,
        "updated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    repo.save_authorization(rec)
    repo.record_audit("AUTH_CREATED", operator, f"Created authorization {aid} for {endpoint_ref} (DRAFT)", rec)
    return rec


def transition_authorization(
    repo: EndpointV3Repository,
    *,
    authorization_id: str,
    target_state: str,
    operator: str,
    rationale: str = "",
) -> dict[str, Any]:
    rec = repo.get_authorization(authorization_id)
    if not rec:
        raise KeyError(f"Authorization not found: {authorization_id}")
    cur = AuthorizationState(rec["state"])
    tgt = AuthorizationState(target_state.upper())
    if tgt != cur and tgt not in ALLOWED_AUTH_TRANSITIONS.get(cur, set()):
        raise ValueError(f"Illegal authorization transition {cur.value} -> {tgt.value}")
    now = _now_iso()
    if tgt == AuthorizationState.ACTIVE and rec["expires_at"] < now:
        rec["state"] = AuthorizationState.EXPIRED.value
        rec["updated_at"] = now
        repo.save_authorization(rec)
        raise ValueError("Cannot activate an expired authorization.")
    rec["state"] = tgt.value
    rec["updated_at"] = now
    if tgt == AuthorizationState.REVOKED:
        rec["revoked_at"] = now
    repo.save_authorization(rec)
    repo.record_audit(f"AUTH_{tgt.value}", operator, rationale or f"Transitioned {authorization_id} {cur.value} -> {tgt.value}", {"authorization_id": authorization_id})
    return rec


def is_collector_authorized(repo: EndpointV3Repository, endpoint_ref: str, collector_name: str) -> tuple[bool, str, dict[str, Any] | None]:
    """Enforce default-off COLLECTION_DISABLED, explicit scope & expiry."""
    now = _now_iso()
    for rec in repo.list_authorizations():
        if rec["endpoint_ref"] != endpoint_ref:
            continue
        if rec["state"] == AuthorizationState.ACTIVE.value:
            if rec["expires_at"] < now:
                rec["state"] = AuthorizationState.EXPIRED.value
                rec["updated_at"] = now
                repo.save_authorization(rec)
                continue
            if collector_name in rec["allowed_collectors"]:
                return True, "AUTHORIZED", rec
    return False, "COLLECTION_DISABLED", None
