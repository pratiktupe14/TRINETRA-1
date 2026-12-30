"""Security Provider Registry, Read-Only AV/Firewall Posture & USB Policy Evaluation."""

from __future__ import annotations

import importlib.util
import platform
import time
from typing import Any

from .config import ProviderState
from .models import SecurityProviderContract


def discover_protection_providers() -> list[dict[str, Any]]:
    """Honest capability registry separating availability, authorization & enabled state."""
    is_win = platform.system().lower() == "windows"
    is_linux = platform.system().lower() == "linux"
    has_yara = importlib.util.find_spec("yara") is not None
    has_yaml = importlib.util.find_spec("yaml") is not None

    providers = [
        SecurityProviderContract(
            provider_id="prov_defender",
            name="Microsoft Defender Antivirus",
            category="ANTIVIRUS",
            availability=ProviderState.READ_ONLY if is_win else ProviderState.UNSUPPORTED_PLATFORM,
            authorization_state=ProviderState.READ_ONLY if is_win else ProviderState.UNSUPPORTED_PLATFORM,
            enabled_state=ProviderState.DISABLED,  # No active remediation / admin changes
            platform="windows",
            reason="Read-only telemetry adapter; remediation & policy edits disabled.",
        ),
        SecurityProviderContract(
            provider_id="prov_win_firewall",
            name="Windows Firewall",
            category="FIREWALL",
            availability=ProviderState.READ_ONLY if is_win else ProviderState.UNSUPPORTED_PLATFORM,
            authorization_state=ProviderState.READ_ONLY if is_win else ProviderState.UNSUPPORTED_PLATFORM,
            enabled_state=ProviderState.DISABLED,
            platform="windows",
            reason="Virtual policy simulation only; physical firewall modifications disabled.",
        ),
        SecurityProviderContract(
            provider_id="prov_wsc",
            name="Windows Security Center",
            category="POSTURE",
            availability=ProviderState.READ_ONLY if is_win else ProviderState.UNSUPPORTED_PLATFORM,
            authorization_state=ProviderState.INSUFFICIENT_PERMISSIONS if is_win else ProviderState.UNSUPPORTED_PLATFORM,
            enabled_state=ProviderState.DISABLED,
            platform="windows",
            reason="WSC elevation never requested automatically.",
        ),
        SecurityProviderContract(
            provider_id="prov_linux_posture",
            name="Linux Security Posture",
            category="POSTURE",
            availability=ProviderState.UNSUPPORTED_PLATFORM if not is_linux else ProviderState.READ_ONLY,
            authorization_state=ProviderState.UNSUPPORTED_PLATFORM if not is_linux else ProviderState.READ_ONLY,
            enabled_state=ProviderState.DISABLED,
            platform="linux",
            reason="Current host is Windows; Linux posture NOT validated on real host.",
        ),
        SecurityProviderContract(
            provider_id="prov_yara",
            name="TRINETRA YARA Engine (Phase 9.3.1)",
            category="DETECTION",
            availability=ProviderState.AVAILABLE if has_yara else ProviderState.DEPENDENCY_MISSING,
            authorization_state=ProviderState.AUTHORIZED,
            enabled_state=ProviderState.READ_ONLY,
            platform="cross-platform",
            reason="Reuses existing yara_engine on benign fixture markers only.",
        ),
        SecurityProviderContract(
            provider_id="prov_sigma",
            name="TRINETRA Sigma Engine (Phase 9.3.1)",
            category="DETECTION",
            availability=ProviderState.AVAILABLE if has_yaml else ProviderState.DEPENDENCY_MISSING,
            authorization_state=ProviderState.AUTHORIZED,
            enabled_state=ProviderState.READ_ONLY,
            platform="cross-platform",
            reason="Reuses existing sigma_engine for offline replay metadata only.",
        ),
        SecurityProviderContract(
            provider_id="prov_edr_enterprise",
            name="Enterprise EDR Integration",
            category="EDR",
            availability=ProviderState.UNCONFIGURED,
            authorization_state=ProviderState.UNCONFIGURED,
            enabled_state=ProviderState.DISABLED,
            platform="cross-platform",
            reason="No enterprise EDR provider configured; never fabricated.",
        ),
    ]
    return [p.model_dump() for p in providers]


def read_antivirus_health_safe() -> dict[str, Any]:
    """Read-only AV posture contract — NEVER claims endpoint is 'clean' when unavailable."""
    is_win = platform.system().lower() == "windows"
    return {
        "provider_id": "prov_defender",
        "available": is_win,
        "telemetry_mode": "READ_ONLY_NO_ELEVATION",
        "real_time_protection_status": "UNVERIFIED_NO_ADMIN_QUERY",
        "signature_freshness": "UNKNOWN_NOT_QUERIED",
        "last_scan_evidence": "UNAVAILABLE_WITHOUT_ELEVATED_QUERY",
        "endpoint_clean_claimed": False,
        "remediation_enabled": False,
        "exclusions_modified": False,
        "missing_capabilities": ["No WMI/MpPreference elevated query executed", "No active scan launched"],
        "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def evaluate_firewall_policy_sim(
    baseline_rules: list[dict[str, Any]],
    proposed_rules: list[dict[str, Any]],
    services: list[dict[str, Any]],
) -> dict[str, Any]:
    """Virtual firewall posture drift, conflict & service-availability impact simulator."""
    base_ids = {r["id"] for r in baseline_rules}
    prop_ids = {r["id"] for r in proposed_rules}
    added = sorted(prop_ids - base_ids)
    removed = sorted(base_ids - prop_ids)

    # Detect allow/deny conflicts on same port
    by_port: dict[int, set[str]] = {}
    for r in proposed_rules:
        by_port.setdefault(int(r.get("port", 0)), set()).add(str(r.get("action", "")).upper())
    conflicts = [{"port": p, "actions": sorted(acts)} for p, acts in sorted(by_port.items()) if len(acts) > 1]

    denied_ports = {int(r["port"]) for r in proposed_rules if str(r.get("action", "")).upper() == "DENY"}
    impacted = [
        {"service": s["name"], "port": s["port"], "available_after": int(s["port"]) not in denied_ports, "critical": bool(s.get("critical", False))}
        for s in services
    ]
    return {
        "evidence_class": "SIMULATED",
        "real_firewall_modified": False,
        "drift_added_rules": added,
        "drift_removed_rules": removed,
        "conflicts": conflicts,
        "service_impact": impacted,
        "critical_services_disrupted": sum(1 for x in impacted if x["critical"] and not x["available_after"]),
    }


def evaluate_usb_device_policy(devices: list[dict[str, Any]], approved_ids: set[str]) -> list[dict[str, Any]]:
    """Virtual policy check for pre-recorded/pseudonymized USB device metadata only."""
    out = []
    for d in devices:
        did = str(d.get("device_ref", "unknown"))
        approved = did in approved_ids
        out.append({
            "device_ref": did,
            "category": d.get("category", "UNKNOWN"),
            "approved": approved,
            "policy_status": "APPROVED_METADATA" if approved else "REVIEW_REQUIRED_UNKNOWN_DEVICE",
            "physical_device_blocked": False,
            "document_contents_collected": False,
        })
    return out
