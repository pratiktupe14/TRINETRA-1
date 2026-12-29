"""Explicit identity telemetry authorization manager (Phase 9.6).

Default posture: COLLECTION_DISABLED until explicitly authorized by an operator.
"""

from __future__ import annotations

import hashlib
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from shield_rca.v3.identity_intelligence.models import ALLOWED_ID_AUTH_TRANSITIONS, AuthState
from shield_rca.v3.identity_intelligence.storage import IdentityV3Repository

ALLOWED_ID_CATEGORIES = frozenset({
    "dataset_replay",
    "auth_metadata",
    "identity_inventory",
    "directory_export",
    "ueba_analytics",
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


def create_id_auth(
    repo: IdentityV3Repository,
    *,
    operator: str,
    approved_source: str,
    scope: str,
    categories: list[str],
    purpose: str,
    expires_in_hours: int = 24,
) -> dict[str, Any]:
    bad = [c for c in categories if c not in ALLOWED_ID_CATEGORIES]
    if bad:
        raise ValueError(f"Unsupported categories: {bad}")
    if not categories or not approved_source.strip() or not scope.strip() or not purpose.strip():
        raise ValueError("approved_source, scope, categories, and purpose are required.")
    now = _now_dt()
    ttl = max(1, min(int(expires_in_hours), 720))
    exp = (now + timedelta(hours=ttl)).strftime("%Y-%m-%dT%H:%M:%SZ")
    aid = "idauth_" + hashlib.sha256(f"{operator}|{approved_source}|{now.isoformat()}|{time.perf_counter_ns()}".encode()).hexdigest()[:12]
    now_s = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    import json
    repo.save_rows(
        "id_authorizations",
        ("authorization_id", "operator", "approved_source", "scope", "categories_json", "purpose", "state", "created_at", "expires_at", "revoked_at", "stop_reason", "updated_at"),
        [(aid, operator, approved_source.strip()[:120], scope.strip()[:160], json.dumps(sorted(set(categories))), purpose.strip()[:300], AuthState.DRAFT.value, now_s, exp, None, None, now_s)],
    )
    repo.record_audit("ID_AUTH_CREATED", operator, f"Created {aid} for {approved_source}")
    return repo.list_rows("id_authorizations", "created_at", limit=1, where_col="authorization_id", where_val=aid)[0]


def transition_id_auth(
    repo: IdentityV3Repository,
    *,
    authorization_id: str,
    target_state: str,
    operator: str,
    rationale: str = "",
) -> dict[str, Any]:
    rows = repo.list_rows("id_authorizations", "created_at", limit=1, where_col="authorization_id", where_val=authorization_id)
    if not rows:
        raise KeyError(f"Authorization not found: {authorization_id}")
    rec = rows[0]
    cur = AuthState(rec["state"])
    tgt = AuthState(target_state.strip().upper())
    if tgt not in ALLOWED_ID_AUTH_TRANSITIONS[cur]:
        raise ValueError(f"Transition {cur.value} -> {tgt.value} not allowed.")
    now_s = _now_iso()
    stop_reason = (rationale or tgt.value)[:250] if tgt in {AuthState.STOPPED, AuthState.REVOKED, AuthState.EMERGENCY_STOPPED, AuthState.EXPIRED} else rec.get("stop_reason")
    rev_at = now_s if tgt == AuthState.REVOKED else rec.get("revoked_at")
    import json
    repo.save_rows(
        "id_authorizations",
        ("authorization_id", "operator", "approved_source", "scope", "categories_json", "purpose", "state", "created_at", "expires_at", "revoked_at", "stop_reason", "updated_at"),
        [(rec["authorization_id"], rec["operator"], rec["approved_source"], rec["scope"], json.dumps(rec["categories"]), rec["purpose"], tgt.value, rec["created_at"], rec["expires_at"], rev_at, stop_reason, now_s)],
    )
    repo.record_audit(f"ID_AUTH_{tgt.value}", operator, f"{authorization_id}: {cur.value} -> {tgt.value}")
    return repo.list_rows("id_authorizations", "created_at", limit=1, where_col="authorization_id", where_val=authorization_id)[0]


def check_id_authorized(
    repo: IdentityV3Repository,
    *,
    approved_source: str,
    category: str,
    now_dt: datetime | None = None,
) -> tuple[bool, str, dict[str, Any] | None]:
    now = now_dt or _now_dt()
    saw_expired = False
    for rec in repo.list_rows("id_authorizations", "created_at", limit=200):
        if rec["approved_source"] != approved_source or category not in rec.get("categories", []):
            continue
        if rec["state"] == AuthState.ACTIVE.value:
            exp = _parse_iso(rec["expires_at"])
            if exp is not None and now >= exp:
                saw_expired = True
                import json
                repo.save_rows(
                    "id_authorizations",
                    ("authorization_id", "operator", "approved_source", "scope", "categories_json", "purpose", "state", "created_at", "expires_at", "revoked_at", "stop_reason", "updated_at"),
                    [(rec["authorization_id"], rec["operator"], rec["approved_source"], rec["scope"], json.dumps(rec["categories"]), rec["purpose"], AuthState.EXPIRED.value, rec["created_at"], rec["expires_at"], None, "TTL_EXPIRED", now.strftime("%Y-%m-%dT%H:%M:%SZ"))],
                )
                continue
            return True, "AUTHORIZED", rec
    return (False, "AUTHORIZATION_EXPIRED", None) if saw_expired else (False, "COLLECTION_DISABLED", None)
