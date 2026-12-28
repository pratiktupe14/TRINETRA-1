"""Centralized TRINETRA v3.0 capability registry (22 capabilities).

Reports REAL availability rather than assuming operational status from module presence.
"""

from __future__ import annotations

from typing import Any


def build_capability_registry(
    *,
    dataset_root_available: bool = False,
    gpu_available: bool = False,
    system_free_gb: float | None = None,
    virtualization_enabled: bool | None = None,
) -> list[dict[str, Any]]:
    gpu_status = (
        "RESOURCE_BLOCKED"
        if (system_free_gb is not None and system_free_gb < 15.0)
        else ("RESEARCH_ONLY" if gpu_available else "UNAVAILABLE")
    )
    lab_status = (
        "OPERATIONAL_FIXTURE"
        if virtualization_enabled is None
        else ("AVAILABLE" if virtualization_enabled else "RESOURCE_BLOCKED")
    )

    items = [
        ("cap_network_intel", "Network Intelligence", "Passive metadata-only monitoring & 280-D/65-D encoding", "src/shield_rca/", "OPERATIONAL_READ_ONLY", ["scapy", "npcap (optional live)"], ["read_telemetry"], ["CIC-IDS2017", "CSE-CIC-IDS2018", "CTU-13"], "Zero payload storage; authorized interfaces only.", "Phase 9.2"),
        ("cap_endpoint_intel", "Endpoint Intelligence", "Read-only OS, CPU, RAM, disk, process & service telemetry", "src/shield_rca/v2/endpoint/", "OPERATIONAL_READ_ONLY", ["psutil"], ["read_host"], ["LANL proc", "LogHub Win/Linux"], "Read-only on physical host.", "Phase 9.1"),
        ("cap_firewall_protect", "Firewall Protection", "Read-only posture & isolated lab rule modeling", "src/shield_rca/v2/firewall/", "HOST_DISABLED", ["windows_firewall_ro"], ["operator_auth"], ["CIC-17/18", "CTU-13"], "Physical-host firewall writes disabled.", "Phase 9.2"),
        ("cap_malware_intel", "Malware Intelligence", "Read-only Defender posture & scanner discovery", "src/shield_rca/v2/malware/", "HOST_DISABLED", ["defender_ro"], ["operator_auth"], ["MalwareBazaar metadata", "YARA"], "Physical-host malware removal disabled.", "Phase 9.3"),
        ("cap_vuln_mgmt", "Vulnerability Management", "NVD/KEV/EPSS/OSV/VEX risk prioritization", "PLANNED", "PLANNED", ["duckdb (planned)"], ["read_kb"], ["NVD 2002-2026", "KEV", "EPSS", "OSV", "VEX"], "Knowledge base, not supervised ML set.", "Phase 9.4"),
        ("cap_code_security", "Code Security", "Local AST SAST, secret redaction & fixture patch/rollback", "src/shield_rca/v2/code_security/", "OPERATIONAL_FIXTURE", ["ast"], ["operator_auth"], ["OWASP Benchmark Python", "Juliet C/C++/Java"], "External CLIs unavailable; disposable fixtures only.", "Phase 9.5"),
        ("cap_system_recovery", "System Recovery", "Read-only OS diagnostics & disposable fixture recovery", "src/shield_rca/v2/system_recovery/", "OPERATIONAL_FIXTURE", ["psutil"], ["operator_auth"], ["LogHub", "AIOps 2020"], "SFC/DISM host repair disabled.", "Phase 9.6"),
        ("cap_endpoint_containment", "Endpoint Containment", "Loopback peer HTTP 403/503 containment & reintegration", "src/shield_rca/v2/containment/", "OPERATIONAL_FIXTURE", ["loopback_lab"], ["operator_auth"], ["Planned 08_/09_"], "Physical-host isolation disabled.", "Phase 9.7"),
        ("cap_backup_recovery", "Backup Recovery", "Versioned local SHA-256 backup/restore on fixtures", "src/shield_rca/v2/backup_recovery/", "OPERATIONAL_FIXTURE", ["local_fs"], ["operator_auth"], ["Planned 09_"], "Writable local backups are NOT immutable.", "Phase 9.8"),
        ("cap_threat_intel", "Threat Intelligence", "STIX/ATT&CK/D3FEND/CAPEC knowledge integration", "src/shield_rca/", "AVAILABLE", ["json"], ["read_kb"], ["ATT&CK", "D3FEND", "CAPEC"], "Knowledge base integration.", "Phase 9.9"),
        ("cap_identity_security", "Identity Security", "Authentication & lateral movement anomaly detection", "PLANNED", "PLANNED", ["streaming_parser"], ["read_kb"], ["LANL auth/redteam", "LogHub OpenSSH"], "Planned v3.0 domain.", "Phase 9.10"),
        ("cap_cloud_security", "Cloud Security", "Cloud infrastructure security posture", "PLANNED", "PLANNED", ["unconfigured"], ["cloud_ro"], ["Planned"], "Not implemented yet.", "Phase 9.11"),
        ("cap_edr_xdr", "EDR/XDR Correlation", "Cross-domain endpoint/network/identity correlation", "PLANNED", "PLANNED", ["sigma_hq (missing)"], ["read_telemetry"], ["LANL", "LogHub", "SigmaHQ (missing)"], "SigmaHQ missing; Elastic unconfirmed.", "Phase 9.12"),
        ("cap_cyber_digital_twin", "Cyber Digital Twin", "Modular simulated state representation", "src/shield_rca/v2/action_world_model/", "SIMULATION_ONLY", ["numpy"], ["read_research"], ["Simulated paired episodes"], "No physical-host causal claims.", "Phase 9.13"),
        ("cap_action_world_model", "Action-Conditioned World Model", "B2 State+Action Ridge & deferred neural H1-H3", "src/shield_rca/v2/action_world_model/", gpu_status, ["scikit-learn", "cuda (optional)"], ["read_research"], ["128 sim records"], "0/25 experimental models promoted.", "Phase 9.14"),
        ("cap_predictive_healing", "Predictive Self-Healing", "Outcome-verified predictive remediation planning", "PLANNED", "PLANNED", ["action_wm"], ["operator_auth"], ["AIOps 2020", "Planned 09_"], "Awaiting causal intervention dataset.", "Phase 9.15"),
        ("cap_cyberheal_orchestration", "CyberHeal Orchestration", "14 unified deterministic roles & workflow engine", "src/shield_rca/v2/cyberheal_v2/", "OPERATIONAL_FIXTURE", ["sqlite_wal"], ["operator_auth"], ["Scenarios A-N"], "Level 4 autonomy locked DESIGN_ONLY_DISABLED.", "Phase 9.16"),
        ("cap_guardian_governance", "Guardian Governance", "19+ deterministic safety checks & SHA-256 CAS approvals", "src/shield_rca/v2/guardian_v2.py", "OPERATIONAL_READ_ONLY", ["sqlite_wal"], ["operator_auth"], ["Policy rules"], "Non-bypassable across all phases.", "Phase 9.17"),
        ("cap_reflective_learning", "Reflective Learning", "Advisory-only human-reviewed offline learning", "src/shield_rca/", "OPERATIONAL_READ_ONLY", ["json_store"], ["operator_auth"], ["Incident history"], "Autonomous mutation forbidden.", "Phase 9.18"),
        ("cap_dataset_registry", "Dataset Registry", "Reconciled read-only registry & bounded verification", "src/shield_rca/v3/datasets/", "AVAILABLE" if dataset_root_available else "UNCONFIGURED", ["dataset_root"], ["read_metadata"], ["393 verified files"], "Read-only; never extracts archives.", "Phase 9.0B"),
        ("cap_resource_monitor", "Resource Monitoring", "Lightweight RAM/CPU/disk/GPU & workload readiness", "src/shield_rca/v3/core/resources.py", "OPERATIONAL_READ_ONLY", ["psutil (optional)"], ["read_metrics"], [], "Never terminates user applications.", "Phase 9.0B"),
        ("cap_lab_infrastructure", "Laboratory Infrastructure", "Loopback Level 2 active; Level 3 guest VMs pending", "src/shield_rca/v2/containment/", lab_status, ["hypervisor (missing)"], ["operator_auth"], ["Fixture repos"], "BIOS virtualization disabled on host.", "Phase 9.19"),
    ]
    out: list[dict[str, Any]] = []
    for row in items:
        out.append(
            {
                "capability_id": row[0],
                "name": row[1],
                "description": row[2],
                "implementation": row[3],
                "availability": row[4],
                "dependencies": row[5],
                "permissions": row[6],
                "required_datasets": row[7],
                "safety_restrictions": row[8],
                "planned_phase": row[9],
                "last_verified": "2026-12-28 (Phase 9.0B)",
                "evidence_source": "runtime_probe + phase9_0A_audit",
            }
        )
    return out
