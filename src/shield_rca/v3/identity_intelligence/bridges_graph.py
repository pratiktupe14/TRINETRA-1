"""Identity graph, cross-domain bridges, IdentityDigitalTwin & CyberHeal advisory (Phase 9.6).

Strictly read-only / non-autonomous:
- Private identity graph is isolated from public threat intelligence KG.
- Zero credential display, zero privilege-escalation paths, zero account mutations.
"""

from __future__ import annotations

import hashlib
import time
from typing import Any

from shield_rca.v3.identity_intelligence.models import AuthEventRecord, IdentityTwinState


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def build_identity_graph(events: list[AuthEventRecord], *, max_edges: int = 200) -> list[dict[str, Any]]:
    counts: dict[tuple[str, str, str, str], int] = {}
    for ev in events:
        if ev.src_device_id:
            k = (ev.source_namespace, ev.identity_id, ev.src_device_id, "AUTHENTICATED_FROM")
            counts[k] = counts.get(k, 0) + 1
        if ev.dst_device_id:
            k = (ev.source_namespace, ev.identity_id, ev.dst_device_id, "AUTHENTICATED_TO")
            counts[k] = counts.get(k, 0) + 1
    out: list[dict[str, Any]] = []
    for (ns, s, d, rtype), cnt in sorted(counts.items(), key=lambda kv: -kv[1])[:max_edges]:
        eid = "iedge_" + hashlib.sha256(f"{ns}|{s}|{d}|{rtype}".encode()).hexdigest()[:14]
        out.append({
            "edge_id": eid,
            "source_namespace": ns,
            "src_node": s,
            "dst_node": d,
            "rel_type": rtype,
            "observation_count": cnt,
            "confidence": "OBSERVED",
            "provenance": "auth_events",
        })
    return out


def build_cross_domain_correlations(identities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    now = _now_iso()
    out: list[dict[str, Any]] = []
    for it in identities[:20]:
        ns = it["source_namespace"]
        out.append({
            "correlation_id": "icorr_ep_" + hashlib.sha256(f"{ns}|{it['identity_id']}|ep".encode()).hexdigest()[:12],
            "identity_id": it["identity_id"],
            "domain": "ENDPOINT_9_4",
            "source_namespace": ns,
            "association_status": "UNMATCHED_OFFLINE_NAMESPACE",
            "evidence_refs": [f"auth_total:{it['auth_total']}"],
            "conflicts": ["Offline dataset identities do not automatically map to the live Phase 9.4 endpoint user."],
            "created_at": now,
        })
        out.append({
            "correlation_id": "icorr_net_" + hashlib.sha256(f"{ns}|{it['identity_id']}|net".encode()).hexdigest()[:12],
            "identity_id": it["identity_id"],
            "domain": "NETWORK_9_5",
            "source_namespace": ns,
            "association_status": "SHARED_LANL_NAMESPACE_CANDIDATE" if ns == "lanl_unified" else "ISOLATED_NAMESPACE",
            "evidence_refs": [f"devices:{it['unique_devices']}"],
            "conflicts": [] if ns == "lanl_unified" else ["Cross-dataset identifier transposition blocked."],
            "created_at": now,
        })
    return out


def build_identity_detection_compatibility() -> list[dict[str, str]]:
    """Honest compatibility matrix against Phase 9.3.1 Detection Engine (zero invented Event IDs)."""
    return [
        {"rule_family": "Sigma OpenSSH Accepted/Failed", "outcome": "MATCH_SUPPORTED", "source": "loghub_openssh", "note": "Outcome, auth_category, rhost_id mapped."},
        {"rule_family": "Sigma PAM Unix Failure", "outcome": "MATCH_SUPPORTED", "source": "loghub_linux", "note": "pam_unix auth failure parsed."},
        {"rule_family": "Sigma Windows Security 4624/4625", "outcome": "INSUFFICIENT_FIELDS", "source": "loghub_windows", "note": "Windows_2k.txt is CBS servicing log, NOT Security Event Log."},
        {"rule_family": "Sigma Kerberos/MFA Policy", "outcome": "NOT_EVALUATED", "source": "lanl_auth", "note": "MFA and full ticket metadata absent in LANL."},
        {"rule_family": "Elastic Quarantined Artifacts", "outcome": "UNSUPPORTED", "source": "elastic_quarantined", "note": "Incomplete .crdownload remains excluded from runtime evaluation."},
        {"rule_family": "YARA Binary Malware Rules", "outcome": "NOT_EVALUATED", "source": "identity_metadata", "note": "Metadata-only authentication stream contains zero binaries."},
    ]


def build_identity_twin_state(
    *,
    source_namespace: str,
    identities_count: int,
    events_count: int,
    health_count: int,
    risk_count: int,
    state_origin: str = "OBSERVED_OFFLINE",
) -> IdentityTwinState:
    now = _now_iso()
    snap_id = "itwin_" + hashlib.sha256(
        f"{source_namespace}|{identities_count}|{events_count}|{state_origin}|{now}|{time.perf_counter_ns()}".encode()
    ).hexdigest()[:14]
    return IdentityTwinState(
        snapshot_id=snap_id,
        created_at=now,
        source_namespace=source_namespace,
        state_origin=state_origin,
        observed_values={"identities": identities_count, "events_sampled": events_count},
        estimated_values={"avg_events_per_identity": round(events_count / max(1, identities_count), 2)},
        simulated_values={"account_action_simulated": False},
        predicted_values={"model_inference_enabled": False},
        missing_feature_mask=["passwords", "mfa_codes", "session_tokens", "geo_location", "wallclock_local_time"],
        account_health_summary={"records": health_count},
        policy_compliance_summary={"mfa_from_live_ad": "UNCONFIGURED_EXPORT_ONLY"},
        baseline_state={"causal_only": True, "zero_mad_guarded": True},
        risk_summary={"assessments": risk_count, "account_mutation_authorized": False},
        legacy_network_models_altered=False,
        training_performed=False,
    )


def build_cyberheal_identity_advisories(reviews: list[dict[str, Any]], risks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    now = _now_iso()
    out: list[dict[str, Any]] = []
    for rv in reviews:
        if rv["review_status"] == "REVIEW_REQUIRED":
            out.append({
                "advisory_id": "iadv_" + hashlib.sha256(f"{rv['identity_id']}|{rv['role_category']}".encode()).hexdigest()[:12],
                "identity_id": rv["identity_id"],
                "title": f"Human Entitlement & Policy Review — {rv['role_category']}",
                "category": "GOVERNANCE_REVIEW",
                "severity": "MEDIUM" if rv["sod_conflict"] else "LOW",
                "guardian_required": True,
                "remediation_authorized": False,
                "host_execution_enabled": False,
                "account_mutation_enabled": False,
                "recommendation": rv["recommendation"],
                "created_at": now,
            })
    if not out:
        out.append({
            "advisory_id": "iadv_none",
            "identity_id": "none",
            "title": "No Urgent Identity Advisory",
            "category": "INFORMATIONAL",
            "severity": "INFORMATIONAL",
            "guardian_required": True,
            "remediation_authorized": False,
            "host_execution_enabled": False,
            "account_mutation_enabled": False,
            "recommendation": "Continue passive monitoring within authorized scope.",
            "created_at": now,
        })
    return out
