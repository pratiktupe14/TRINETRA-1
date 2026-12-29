"""Honest Identity Dataset Source Registry (Phase 9.6 Task 4).

Distinguishes real LANL authentication/process/redteam/DNS/flow archives,
LogHub OpenSSH/Linux/Windows (explicitly noting Windows_2k.txt is CBS system log, NOT Security auth),
and optional AD export-only status.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def audit_identity_sources(dataset_root: Path | None) -> list[dict[str, Any]]:
    specs = [
        (
            "lanl_auth",
            "LANL Unified Authentication Logs",
            "lanl_unified",
            "COMPLETE_DATASET",
            "02_identity_security/lanl/authentication/auth.txt.gz",
            "GZIP_CSV",
            "RELATIVE_SECONDS",
            False,
            ["auth_outcome_stats", "identity_inventory", "device_association", "ueba_baselines"],
            ["wallclock_time_of_day", "mfa_status", "password_policy", "session_duration"],
            {"streaming_only": True, "license": "LANL Open Research"},
        ),
        (
            "lanl_proc",
            "LANL Process Execution Events",
            "lanl_unified",
            "COMPLETE_DATASET",
            "02_identity_security/lanl/processes/proc.txt.gz",
            "GZIP_CSV",
            "RELATIVE_SECONDS",
            False,
            ["identity_process_correlation", "host_activity_context"],
            ["command_line_arguments", "auth_outcome_inference"],
            {"streaming_only": True, "license": "LANL Open Research"},
        ),
        (
            "lanl_redteam",
            "LANL Red-Team Labels (Positive Only)",
            "lanl_unified",
            "PARTIAL_LABELS",
            "02_identity_security/lanl/redteam_labels/redteam.txt.gz",
            "GZIP_CSV",
            "RELATIVE_SECONDS",
            True,
            ["limited_positive_ground_truth"],
            ["negative_label_inference", "full_recall_claims"],
            {"note": "Unlabelled LANL events must NOT be treated as verified benign."},
        ),
        (
            "lanl_flows",
            "LANL Network Flows (Shared Namespace)",
            "lanl_unified",
            "COMPLETE_DATASET",
            "02_identity_security/lanl/network_flows/flows.txt.gz",
            "GZIP_CSV",
            "RELATIVE_SECONDS",
            False,
            ["network_identity_correlation"],
            ["payload_inspection"],
            {"shared_namespace": "lanl_unified"},
        ),
        (
            "lanl_dns",
            "LANL DNS Lookups (Shared Namespace)",
            "lanl_unified",
            "COMPLETE_DATASET",
            "02_identity_security/lanl/dns/dns.txt.gz",
            "GZIP_CSV",
            "RELATIVE_SECONDS",
            False,
            ["dns_host_context"],
            ["nxdomain_rates", "user_attribution_without_join"],
            {"shared_namespace": "lanl_unified"},
        ),
        (
            "loghub_openssh",
            "LogHub OpenSSH 2k Raw Logs",
            "loghub_openssh",
            "SAMPLE_DATASET_2K",
            "03_system_intelligence/loghub_openssh/OpenSSH_2k.log.txt",
            "RAW_TEXT_LOG",
            "SYSLOG_MONTH_DAY_HMS_NO_YEAR",
            False,
            ["ssh_auth_failure_parsing", "ssh_auth_success_parsing", "service_auth_review"],
            ["full_year_wallclock_ordering", "mfa_posture"],
            {"note": "Contains real SSH Accepted/Failed lines; no year field in syslog header."},
        ),
        (
            "loghub_linux",
            "LogHub Linux 2k Raw Logs",
            "loghub_linux",
            "SAMPLE_DATASET_2K",
            "03_system_intelligence/loghub_linux/Linux_2k.txt",
            "RAW_TEXT_LOG",
            "SYSLOG_MONTH_DAY_HMS_NO_YEAR",
            False,
            ["pam_auth_failure_parsing", "linux_host_context"],
            ["mfa_posture", "complete_session_reconstruction"],
            {"note": "Contains pam_unix authentication failure lines."},
        ),
        (
            "loghub_windows",
            "LogHub Windows 2k (CBS System Log)",
            "loghub_windows",
            "NON_AUTH_SYSTEM_LOG",
            "03_system_intelligence/loghub_windows/Windows_2k.txt",
            "RAW_TEXT_LOG",
            "LOCAL_TIMESTAMP",
            False,
            ["windows_cbs_health_reference"],
            ["windows_security_auth_events", "kerberos_logon_analysis", "event_4624_4625_parsing"],
            {"warning": "Windows_2k.txt contains CBS/servicing logs, NOT Windows Security authentication events."},
        ),
    ]
    out: list[dict[str, Any]] = []
    for sid, name, ns, cls, rel, fmt, tsem, has_lbl, sup, unsup, det in specs:
        p = (dataset_root / rel) if dataset_root else None
        exists = bool(p and p.exists())
        out.append({
            "source_id": sid,
            "display_name": name,
            "namespace": ns,
            "classification": cls if exists else "MISSING",
            "relative_path": rel,
            "format": fmt,
            "size_bytes": p.stat().st_size if exists and p else 0,
            "integrity_status": "VERIFIED_PRESENT" if exists else "MISSING",
            "timestamp_semantics": tsem,
            "has_labels": 1 if has_lbl else 0,
            "supported_purposes": sup,
            "unsupported_purposes": unsup,
            "details": det,
        })
    return out
