"""UEBA baselines, anomalies, account health, privileged governance, MFA & AD export adapter (Phase 9.6)."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import time
from collections import Counter, defaultdict
from typing import Any

from shield_rca.v3.identity_intelligence.models import (
    AccountHealthState,
    AuthEventRecord,
    DirectoryCapability,
    MfaPostureState,
    RiskLevel,
)
from shield_rca.v3.identity_intelligence.privacy import is_credential_field_name, pseudonymize_identity
from shield_rca.v3.network_intelligence.scientific_validation import evaluate_baseline_method


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def build_identity_inventory(events: list[AuthEventRecord], class_map: dict[str, str] | None = None) -> list[dict[str, Any]]:
    cmap = class_map or {}
    agg: dict[str, dict[str, Any]] = {}
    now = _now_iso()
    for ev in events:
        rec = agg.setdefault(ev.identity_id, {
            "identity_id": ev.identity_id,
            "source_namespace": ev.source_namespace,
            "classification": cmap.get(ev.identity_id, "OBSERVED_IDENTITY"),
            "first_ts": ev.relative_timestamp_s,
            "last_ts": ev.relative_timestamp_s,
            "auth_total": 0,
            "auth_success": 0,
            "auth_failure": 0,
            "devices": set(),
            "auth_cats": Counter(),
        })
        rec["auth_total"] += 1
        if ev.outcome == "SUCCESS":
            rec["auth_success"] += 1
        elif ev.outcome == "FAILURE":
            rec["auth_failure"] += 1
        if ev.src_device_id:
            rec["devices"].add(ev.src_device_id)
        if ev.dst_device_id:
            rec["devices"].add(ev.dst_device_id)
        rec["auth_cats"][ev.auth_category] += 1
        if ev.relative_timestamp_s is not None:
            rec["first_ts"] = ev.relative_timestamp_s if rec["first_ts"] is None else min(rec["first_ts"], ev.relative_timestamp_s)
            rec["last_ts"] = ev.relative_timestamp_s if rec["last_ts"] is None else max(rec["last_ts"], ev.relative_timestamp_s)

    out: list[dict[str, Any]] = []
    for r in agg.values():
        out.append({
            "identity_id": r["identity_id"],
            "source_namespace": r["source_namespace"],
            "classification": r["classification"],
            "first_seen_label": f"t+{r['first_ts']:.0f}s" if r["first_ts"] is not None else "SYSLOG_NO_YEAR",
            "last_seen_label": f"t+{r['last_ts']:.0f}s" if r["last_ts"] is not None else "SYSLOG_NO_YEAR",
            "auth_total": r["auth_total"],
            "auth_success": r["auth_success"],
            "auth_failure": r["auth_failure"],
            "unique_devices": len(r["devices"]),
            "management_status": "UNMANAGED_OBSERVED",
            "confidence": "MODERATE",
            "health_state": AccountHealthState.OBSERVED.value,
            "metadata": {"top_auth_categories": dict(r["auth_cats"].most_common(5)), "devices_sample": sorted(r["devices"])[:8]},
            "updated_at": now,
        })
    return out


def build_auth_windows_and_sessions(events: list[AuthEventRecord], *, window_s: int = 300) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    buckets: dict[tuple[str, int], dict[str, Any]] = {}
    now = _now_iso()
    for ev in events:
        b = int((ev.relative_timestamp_s or 0.0) // window_s) * window_s
        key = (ev.source_namespace, b)
        w = buckets.setdefault(key, {
            "total": 0, "ok": 0, "fail": 0, "unk": 0, "idents": set(), "devs": set(),
        })
        w["total"] += 1
        if ev.outcome == "SUCCESS":
            w["ok"] += 1
        elif ev.outcome == "FAILURE":
            w["fail"] += 1
        else:
            w["unk"] += 1
        w["idents"].add(ev.identity_id)
        if ev.src_device_id:
            w["devs"].add(ev.src_device_id)
        if ev.dst_device_id:
            w["devs"].add(ev.dst_device_id)

    win_rows = [
        {
            "window_id": f"iwin_{ns}_{b}",
            "source_namespace": ns,
            "window_label": f"t+{b}s..t+{b+window_s}s" if ns == "lanl_unified" else f"{ns}_bucket_{b}",
            "window_start_s": float(b),
            "total_events": w["total"],
            "success_count": w["ok"],
            "failure_count": w["fail"],
            "unknown_count": w["unk"],
            "unique_identities": len(w["idents"]),
            "unique_devices": len(w["devs"]),
            "created_at": now,
        }
        for (ns, b), w in sorted(buckets.items())
    ]

    # Honest session reconstruction status (do NOT invent session boundaries!)
    sessions = [
        {
            "session_id": f"sess_unsupported_{ns}",
            "source_namespace": ns,
            "status": "SESSION_RECONSTRUCTION_UNSUPPORTED",
            "identity_id": None,
            "reason": "Source lacks paired logon/logoff tokens and session correlation IDs; session boundaries are NOT invented.",
            "details": {"events_observed": sum(1 for e in events if e.source_namespace == ns), "tokens_collected": False},
            "created_at": now,
        }
        for ns in sorted({e.source_namespace for e in events})
    ]
    return win_rows, sessions


def build_account_health_and_reviews(synthetic_items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Evaluate account health, privileged governance (SoD/overdue) & MFA posture on synthetic fixtures."""
    now = _now_iso()
    health_rows: list[dict[str, Any]] = []
    review_rows: list[dict[str, Any]] = []
    risk_rows: list[dict[str, Any]] = []

    for it in synthetic_items:
        iid = it["identity_id"]
        ns = it["source_namespace"]
        findings: list[str] = []
        if it["dormant"]:
            findings.append("Account marked dormant in fixture metadata (no automated lock applied).")
        if not it["owner"]:
            findings.append("Missing assigned account owner metadata.")
        if it["mfa"] == MfaPostureState.VERIFIED_DISABLED.value:
            findings.append("MFA reported VERIFIED_DISABLED in administrative fixture.")
        if it["overdue"]:
            findings.append("Periodic entitlement review overdue.")
        if it["sod_conflict"]:
            findings.append("Separation-of-duty policy conflict flagged for human review.")

        health_rows.append({
            "health_id": f"ih_{iid}",
            "identity_id": iid,
            "source_namespace": ns,
            "state": AccountHealthState.VERIFIED.value,
            "activity_status": "DORMANT" if it["dormant"] else "ACTIVE",
            "mfa_status": it["mfa"],
            "owner_assigned": 1 if it["owner"] else 0,
            "stale_entitlements": 1 if it["overdue"] else 0,
            "findings": findings or ["No governance issues flagged in fixture."],
            "observed_at": now,
        })
        review_rows.append({
            "review_id": f"irv_{iid}",
            "identity_id": iid,
            "role_category": it["role"],
            "review_status": "REVIEW_REQUIRED" if (it["overdue"] or it["sod_conflict"]) else "CURRENT",
            "owner_ref": f"owner_{iid[:8]}" if it["owner"] else None,
            "sod_conflict": 1 if it["sod_conflict"] else 0,
            "overdue": 1 if it["overdue"] else 0,
            "expires_at": "2027-01-31T00:00:00Z",
            "recommendation": "Assign owner and schedule human access review before next cycle." if (it["overdue"] or it["sod_conflict"] or not it["owner"]) else "Maintain scheduled review cadence.",
            "created_at": now,
        })

        # Transparent, non-autonomous risk assessment (explicitly separates risk/confidence/completeness)
        weight_sum = (2 if it["mfa"] == "VERIFIED_DISABLED" else 0) + (2 if it["sod_conflict"] else 0) + (1 if it["dormant"] else 0) + (1 if it["overdue"] else 0) + (1 if not it["owner"] else 0)
        level = RiskLevel.HIGH.value if weight_sum >= 5 else (RiskLevel.MEDIUM.value if weight_sum >= 2 else RiskLevel.LOW.value)
        risk_rows.append({
            "risk_id": f"irisk_{iid}",
            "identity_id": iid,
            "source_namespace": ns,
            "risk_level": level,
            "confidence": "MODERATE",
            "severity": level,
            "completeness": 0.9,
            "contributions": {
                "score_heuristic_not_probability": weight_sum,
                "mfa_disabled": it["mfa"] == "VERIFIED_DISABLED",
                "sod_conflict": it["sod_conflict"],
                "dormant": it["dormant"],
                "overdue_review": it["overdue"],
                "missing_owner": not it["owner"],
            },
            "account_mutation_authorized": 0,
            "created_at": now,
        })
    return health_rows, review_rows, risk_rows


def parse_directory_export_safe(raw_text: str, *, fmt: str = "csv", namespace: str = "ad_export") -> dict[str, Any]:
    """Read-only, credential-stripping sanitized administrative directory export adapter."""
    f = fmt.strip().lower()
    if f == "csv":
        rows = list(csv.DictReader(io.StringIO(raw_text)))
    elif f == "json":
        obj = json.loads(raw_text)
        rows = obj if isinstance(obj, list) else [obj]
    else:
        raise ValueError(f"Unsupported directory export format: {fmt}")

    stripped_cols: set[str] = set()
    clean_rows: list[dict[str, Any]] = []
    for r in rows[:2000]:
        out: dict[str, Any] = {}
        for k, v in r.items():
            if is_credential_field_name(k):
                stripped_cols.add(k)
                continue
            if str(k).lower() in {"samaccountname", "userprincipalname", "username", "account", "name"}:
                out["identity_id"] = pseudonymize_identity(str(v), namespace=namespace, prefix="dir")
            else:
                out[k] = v
        clean_rows.append(out)
    return {
        "capability_state": DirectoryCapability.EXPORT_ONLY.value,
        "live_domain_connected": False,
        "rows_imported": len(clean_rows),
        "credential_columns_stripped": sorted(stripped_cols),
        "records": clean_rows,
    }


def evaluate_ueba_baselines(windows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Run causal UEBA baseline checks (MAD + zero-MAD guard + warm-up abstention)."""
    by_ns: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for w in windows:
        by_ns[w["source_namespace"]].append(w)
    now = _now_iso()
    baselines: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []
    for ns, items in by_ns.items():
        series = [float(x["total_events"]) for x in items]
        res = evaluate_baseline_method(series, method="mad", warmup_min=5, threshold=3.5)
        n = len(series)
        status = "ACTIVE" if n >= 5 else "WARMING_UP"
        med = sorted(series)[n // 2] if series else None
        baselines.append({
            "baseline_id": f"ibl_{ns}_total_events",
            "scope_type": "ORGANIZATIONAL_NAMESPACE",
            "scope_id": ns,
            "metric_name": "total_events",
            "median_val": round(med, 3) if med is not None else None,
            "mad_val": None,
            "ewma_val": None,
            "p95_val": round(sorted(series)[min(n - 1, max(0, int(0.95 * n)))], 3) if series else None,
            "samples_count": n,
            "status": status,
            "frozen": 0,
            "updated_at": now,
        })
        for w, pred in zip(items, res["predictions"]):
            if pred == 1:
                anomalies.append({
                    "evidence_id": "ianom_" + hashlib.sha256(f"{ns}|{w['window_id']}".encode()).hexdigest()[:12],
                    "identity_id": f"aggregate:{ns}",
                    "source_namespace": ns,
                    "window_label": w["window_label"],
                    "metric_name": "total_events",
                    "observed_value": float(w["total_events"]),
                    "reference_value": float(med or 0.0),
                    "deviation": 3.5,
                    "status": "STATISTICAL_DEVIATION_NOT_CONFIRMED_COMPROMISE",
                    "severity": "LOW",
                    "confidence": "MODERATE",
                    "benign_alternatives": ["Shift login wave", "Scheduled batch/service restart", "Planned patch deployment"],
                    "missing_evidence": "Session tokens, MFA outcome logs, endpoint lineage, and verified ground truth.",
                    "recommendation": "Review correlated device/endpoint context before escalating.",
                    "created_at": now,
                })
    return baselines, anomalies
