"""Offline indicator matching (with expiry) & time-window event correlation (Phase 9.3.1)."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any


def match_offline_indicator(
    value: str,
    indicator_catalog: list[dict[str, Any]],
    *,
    as_of_iso: str | None = None,
) -> dict[str, Any]:
    """Match an indicator strictly offline while honoring expiration timestamps."""
    now_iso = as_of_iso or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    needle = value.strip().lower()
    matches = []
    expired_skipped = 0
    for ind in indicator_catalog:
        if str(ind.get("value", "")).strip().lower() != needle:
            continue
        exp = ind.get("expires_at")
        if exp and str(exp) < now_iso:
            expired_skipped += 1
            continue
        matches.append({
            "indicator_id": ind.get("indicator_id"),
            "type": ind.get("type"),
            "confidence": ind.get("confidence", "UNKNOWN"),
            "source": ind.get("source", "offline_catalog"),
            "expires_at": exp,
        })
    return {
        "queried_value": needle,
        "as_of_utc": now_iso,
        "matched": len(matches) > 0,
        "matches": matches,
        "expired_matches_ignored": expired_skipped,
        "external_network_lookup": False,
    }


def _parse_ts(ts: str) -> float:
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return dt.timestamp()
    except Exception:
        return 0.0


def correlate_alerts_by_window(
    alerts: list[dict[str, Any]],
    *,
    window_seconds: int = 300,
) -> list[dict[str, Any]]:
    """Deterministic host-scoped time-window correlation sorting out-of-order events."""
    ordered = sorted(
        alerts,
        key=lambda a: (str(a.get("host", "")), _parse_ts(str(a.get("first_seen_at") or a.get("timestamp") or "")), str(a.get("alert_id", ""))),
    )
    groups: list[dict[str, Any]] = []
    for a in ordered:
        host = str(a.get("host", "unknown"))
        t = _parse_ts(str(a.get("first_seen_at") or a.get("timestamp") or ""))
        placed = False
        for g in reversed(groups):
            if g["host"] == host and abs(t - g["_end_ts"]) <= window_seconds:
                g["alert_ids"].append(a.get("alert_id"))
                g["techniques"] = sorted(set(g["techniques"]) | set(a.get("attack_techniques") or []))
                g["_end_ts"] = max(g["_end_ts"], t)
                g["alert_count"] = len(g["alert_ids"])
                placed = True
                break
        if not placed:
            gid = "grp_" + hashlib.sha256(f"{host}|{a.get('alert_id')}|{window_seconds}".encode()).hexdigest()[:12]
            groups.append({
                "group_id": gid,
                "host": host,
                "window_seconds": window_seconds,
                "alert_ids": [a.get("alert_id")],
                "techniques": sorted(set(a.get("attack_techniques") or [])),
                "alert_count": 1,
                "_start_ts": t,
                "_end_ts": t,
                "out_of_order_sorted": True,
            })
    for g in groups:
        g.pop("_start_ts", None)
        g.pop("_end_ts", None)
    return groups
