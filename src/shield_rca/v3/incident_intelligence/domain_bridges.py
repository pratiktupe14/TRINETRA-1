"""Read-only bridges across all 10 TRINETRA domains + CyberHeal 14-role advisory handoff (Phase 9.8).

Guarantees:
- Never modifies any source database (cyberheal.db opened with SQLite URI mode=ro!).
- Graceful degradation when optional domain databases are absent.
- Zero duplicate agents: references canonical CYBERHEAL_14_ROLES.
- All response plans remain advisory: guardian_required=True, remediation_authorized=False.
"""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any

from shield_rca.v3.incident_intelligence.config import (
    ACCOUNT_MUTATION_ENABLED,
    AUTO_RETRAIN_ENABLED,
    CYBERHEAL_14_ROLES,
    GUARDIAN_REQUIRED,
    HOST_EXECUTION_ENABLED,
    REMEDIATION_AUTHORIZED,
)
from shield_rca.v3.incident_intelligence.evidence_contracts import utc_now_iso

_DOMAIN_SOURCES: list[tuple[str, str, str]] = [
    ("VULNERABILITY", "Phase 9.1 Vulnerability Intelligence", r"D:\TRINETRA\dataset\12_processed\parquet\vulnerability_intelligence"),
    ("THREAT_INTEL", "Phase 9.2 Threat Intel & Knowledge Graph", r"D:\TRINETRA\dataset\12_processed\knowledge_graph\trinetra_kg_v3.sqlite"),
    ("DETECTION", "Phase 9.3.1 Detection Engineering", r"D:\TRINETRA\dataset\12_processed\detection_engineering\trinetra_detection_v3.sqlite"),
    ("ENDPOINT", "Phase 9.4 Endpoint Intelligence", r"D:\TRINETRA\dataset\12_processed\endpoint_intelligence\trinetra_endpoint_v3.sqlite"),
    ("NETWORK", "Phase 9.5.1 Network Intelligence", r"D:\TRINETRA\dataset\12_processed\network_intelligence\trinetra_network_v3.sqlite"),
    ("IDENTITY", "Phase 9.6 Identity Intelligence", r"D:\TRINETRA\dataset\12_processed\identity_intelligence\trinetra_identity_v3.sqlite"),
    ("AI_ANOMALY", "Phase 9.7.1 AI Anomaly Research", r"D:\TRINETRA\research\v3\phase9_7_1\trinetra_anomaly_v3.sqlite"),
    ("CYBERHEAL_INCIDENT", "Legacy Operational CyberHeal DB (RO)", r"D:\TRINETRA\TRINETRA-main\artifacts\incidents\cyberheal.db"),
    ("SYSTEM_RECOVERY", "Phase 7.5 System Recovery", r"D:\TRINETRA\TRINETRA-main\src\shield_rca\v2\system_recovery"),
    ("BACKUP_RECOVERY", "Phase 7.7 Backup & Recovery", r"D:\TRINETRA\TRINETRA-main\src\shield_rca\v2\backup_recovery"),
]


def probe_domain_bridges() -> list[dict[str, Any]]:
    """Non-mutating availability probe across all 10 approved domains."""
    out: list[dict[str, Any]] = []
    for dom, label, path_s in _DOMAIN_SOURCES:
        p = Path(path_s)
        exists = p.exists()
        status = "AVAILABLE_READ_ONLY" if exists else "PARTIAL_OR_ABSENT"
        record_hint: int | None = None
        if exists and p.suffix in {".sqlite", ".db"}:
            try:
                uri = f"file:{p.as_posix()}?mode=ro"
                con = sqlite3.connect(uri, uri=True, timeout=5.0)
                try:
                    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
                    if "incidents" in tables:
                        record_hint = int(con.execute("SELECT COUNT(*) FROM incidents").fetchone()[0])
                    elif "ai_training_jobs" in tables:
                        record_hint = int(con.execute("SELECT COUNT(*) FROM ai_training_jobs").fetchone()[0])
                    else:
                        record_hint = len(tables)
                finally:
                    con.close()
            except Exception:
                status = "DEGRADED_READ_ERROR"
        out.append({
            "domain": dom,
            "label": label,
            "source_path": p.name,
            "mode": "READ_ONLY",
            "status": status,
            "record_or_table_hint": record_hint,
            "privacy": "PSEUDONYMOUS_FILTERED",
            "mutation_allowed": False,
        })
    return out


def build_cyberheal_investigation_handoff(incident: dict[str, Any], hypotheses: list[dict[str, Any]], *, max_depth: int = 14) -> dict[str, Any]:
    """Structured advisory handoff mapped across existing 14 CyberHeal roles (no duplicate agents!)."""
    steps = []
    for idx, role_spec in enumerate(CYBERHEAL_14_ROLES[: max(1, min(max_depth, len(CYBERHEAL_14_ROLES)))], 1):
        steps.append({
            "step": idx,
            "role": role_spec["role"],
            "stage": role_spec["stage"],
            "authority": role_spec["authority"],
            "status": "ADVISORY_READY" if role_spec["role"] != "ExecutorAgent" else "DISABLED_SAFE_MODE",
        })
    top_hyp = hypotheses[0]["category"] if hypotheses else "UNKNOWN_CAUSE"
    hid = "chinv_" + hashlib.sha256(f"{incident['incident_id']}|{top_hyp}|{incident['incident_version']}".encode()).hexdigest()[:12]
    return {
        "handoff_id": hid,
        "incident_id": incident["incident_id"],
        "roles_engaged": len(steps),
        "top_hypothesis": top_hyp,
        "guardian_required": GUARDIAN_REQUIRED,
        "remediation_authorized": REMEDIATION_AUTHORIZED,
        "host_execution_enabled": HOST_EXECUTION_ENABLED,
        "account_mutation_enabled": ACCOUNT_MUTATION_ENABLED,
        "auto_retrain_enabled": AUTO_RETRAIN_ENABLED,
        "max_workflow_depth": max_depth,
        "workflow_steps": steps,
        "created_at": utc_now_iso(),
    }


def build_advisory_response_plan(incident: dict[str, Any], hypotheses: list[dict[str, Any]]) -> dict[str, Any]:
    """Build strictly advisory defensive response plan requiring Guardian + human review."""
    pid = "plan_" + hashlib.sha256(f"{incident['incident_id']}|{incident['incident_version']}".encode()).hexdigest()[:12]
    actions = [
        "Request additional read-only telemetry from affected domain owners",
        "Review application & system health indicators for corroboration",
        "Verify backup readiness & integrity manifests",
        "Escalate confirmed findings to authorized SOC administrator",
    ]
    return {
        "plan_id": pid,
        "incident_id": incident["incident_id"],
        "evidence_refs": incident["evidence_ids"],
        "objective": f"Safe read-only investigation & verification for {incident['category']}",
        "recommended_actions": actions,
        "guardian_required": GUARDIAN_REQUIRED,
        "human_approval_required": True,
        "remediation_authorized": REMEDIATION_AUTHORIZED,
        "host_execution_enabled": HOST_EXECUTION_ENABLED,
        "account_mutation_enabled": ACCOUNT_MUTATION_ENABLED,
        "verification_criteria": "Independent observed telemetry confirms service stability before closure.",
        "rollback_considerations": "No automated changes applied; zero rollback required.",
        "created_at": utc_now_iso(),
    }
