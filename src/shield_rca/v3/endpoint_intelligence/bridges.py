"""Advisory bridges: Detection (9.3.1), Knowledge Graph (9.2), CyberHeal & World Model (Phase 9.4)."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from shield_rca.v3.endpoint_intelligence.models import WorldModelEndpointContext


def assess_detection_field_compatibility() -> dict[str, Any]:
    """Honest before/after field compatibility between minimal logs & authorized endpoint telemetry."""
    before_fields = ["Timestamp", "Host", "Service", "Message"]
    after_fields = ["Timestamp", "Host", "ProcessName", "PID", "PPID", "CreateTime", "MemoryMB", "ServiceName", "FIM_SHA256", "AV_Enabled", "FW_Enabled"]
    missing_still = ["CommandLine (disabled by default for privacy)", "Hashes (opt-in FIM allowlist only)", "Sysmon EventID (requires authorized Sysmon/pywin32)"]
    return {
        "before_phase9_4_fields": before_fields,
        "after_phase9_4_fields": after_fields,
        "newly_available_fields": sorted(set(after_fields) - set(before_fields)),
        "still_missing_by_policy_or_os": missing_still,
        "command_lines_collected_by_default": False,
        "compatible_rule_categories": ["service_health", "file_integrity", "resource_exhaustion", "security_posture", "linux_syslog_offline"],
        "requires_additional_auth_for": ["windows_security_eventlog", "sysmon_process_cmdline"],
        "warning": "No synthetic metric inflation; operational validation remains separate from synthetic fixtures.",
    }


def build_private_kg_context(endpoint_ref: str, posture: dict[str, Any] | None, anomalies: list[dict[str, Any]]) -> dict[str, Any]:
    """Logically isolated private endpoint context referencing public KG without mutating it."""
    return {
        "scope": "PRIVATE_LOCAL_ENDPOINT_CONTEXT",
        "published_to_public_kg": False,
        "endpoint_ref": endpoint_ref,
        "linked_public_kg_snapshot": "kgs_cbc15565d2",
        "posture_findings_count": len((posture or {}).get("findings") or []),
        "open_anomaly_count": sum(1 for a in anomalies if a.get("category") in {"UNUSUAL", "SUSTAINED_DEVIATION", "HEALTH_DEGRADATION", "REVIEW_REQUIRED"}),
        "offensive_paths_generated": False,
        "remediation_authorized": False,
    }


def build_cyberheal_endpoint_advisory(
    *,
    endpoint_ref: str,
    finding_type: str,
    summary: str,
    evidence_refs: list[str],
    recommended_review: str,
) -> dict[str, Any]:
    """Guardian-isolated advisory packet reusing existing CyberHeal agents (0 duplicates)."""
    pid = "epadv_" + hashlib.sha256(f"{endpoint_ref}|{finding_type}|{summary}".encode()).hexdigest()[:14]
    return {
        "packet_id": pid,
        "endpoint_ref": endpoint_ref,
        "target_agent_context": "HostRecoveryAgent",
        "finding_type": finding_type,
        "problem_description": summary,
        "supporting_evidence": evidence_refs,
        "missing_information": ["Operator approval required before any host remediation"],
        "recommended_human_review": recommended_review,
        "suggested_verification_criteria": ["Confirm baseline recovery over >=3 consecutive samples"],
        "remediation_authorized": False,
        "host_execution_enabled": False,
        "automatic_blocking_enabled": False,
        "automatic_patching_enabled": False,
        "automatic_quarantine_enabled": False,
        "safe_mode": True,
        "guardian_required": True,
        "duplicate_agent_created": False,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def build_world_model_endpoint_interface(
    *,
    endpoint_ref: str,
    latest_resource: dict[str, Any] | None,
    posture: dict[str, Any] | None,
    anomalies: list[dict[str, Any]],
) -> dict[str, Any]:
    """Strictly advisory future research interface (legacy 280-D/31-D/65-D untouched)."""
    missing = []
    if not latest_resource:
        missing.append("resource_state")
    if not posture:
        missing.append("security_posture_state")
    ctx = WorldModelEndpointContext(
        endpoint_ref=endpoint_ref,
        resource_state={k: latest_resource.get(k) for k in ("cpu_percent", "ram_used_percent", "ram_available_gb")} if latest_resource else {},
        security_posture_state={"findings_count": len((posture or {}).get("findings") or [])} if posture else {},
        detection_summary={"anomaly_observations": len(anomalies)},
        evidence_confidence="MEDIUM" if (latest_resource and posture) else "LOW",
        missing_field_mask=missing,
    )
    return ctx.model_dump()
