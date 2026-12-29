"""Canonical 14-Agent Registry & Capability Matrix (reuses Phase 9.8 CYBERHEAL_14_ROLES)."""

from __future__ import annotations

from typing import Any

from shield_rca.v3.incident_intelligence.config import CYBERHEAL_14_ROLES

_META: dict[str, dict[str, Any]] = {
    "IntakeAgent": {"id": "01", "source": "cyberheal/intake_adapter", "input": "IncidentEnvelope", "output": "WorkflowCreated", "timeout_s": 5.0, "fail": "REJECT_MALFORMED"},
    "SentinelAgent": {"id": "02", "source": "v3/anomaly_intelligence", "input": "EvidenceBundle", "output": "AnomalySignals", "timeout_s": 10.0, "fail": "MARK_MISSING_EVIDENCE"},
    "ThreatIntelAgent": {"id": "03", "source": "v3/threat_intelligence", "input": "EntityIndicators", "output": "EnrichedContext", "timeout_s": 10.0, "fail": "CONTINUE_READ_ONLY"},
    "DiagnosisAgent": {"id": "04", "source": "v3/incident_intelligence", "input": "EvidenceSet", "output": "DiagnosisResult", "timeout_s": 12.0, "fail": "ESCALATE_UNKNOWN"},
    "CausorAgent": {"id": "05", "source": "v3/incident_intelligence/root_cause_graph", "input": "DiagnosisResult", "output": "RankedHypotheses", "timeout_s": 12.0, "fail": "UNKNOWN_CAUSE"},
    "PlannerAgent": {"id": "06", "source": "v3/cyberheal_orchestration/orchestrator", "input": "RankedHypotheses", "output": "RecoveryPlan", "timeout_s": 10.0, "fail": "PROPOSE_HUMAN_REVIEW"},
    "GuardianAgent": {"id": "07", "source": "cyberheal/guardian_engine + v3/engines", "input": "RecoveryPlan", "output": "GuardianDecision", "timeout_s": 5.0, "fail": "DEFAULT_DENY"},
    "ApprovalGate": {"id": "08", "source": "v3/cyberheal_orchestration/engines", "input": "GuardianDecision", "output": "ApprovalRecord", "timeout_s": 300.0, "fail": "EXPIRE_BLOCK"},
    "ExecutorAgent": {"id": "09", "source": "v3/action_conditioned_world_model/fixture_lab", "input": "ApprovedPlan", "output": "FixtureExecResult", "timeout_s": 15.0, "fail": "TRIGGER_ROLLBACK"},
    "VerifierAgent": {"id": "10", "source": "v3/cyberheal_orchestration/engines", "input": "FixtureExecResult", "output": "VerificationRecord", "timeout_s": 10.0, "fail": "VERIFICATION_FAILED"},
    "FinalStatusAgent": {"id": "11", "source": "v3/cyberheal_orchestration/orchestrator", "input": "VerificationRecord", "output": "WorkflowTerminalState", "timeout_s": 5.0, "fail": "ESCALATE"},
    "ScribeAgent": {"id": "12", "source": "v3/cyberheal_orchestration/storage", "input": "WorkflowEvents", "output": "AuditChainEntries", "timeout_s": 5.0, "fail": "HALT_ON_WRITE_ERROR"},
    "ReflectiveLearningAgent": {"id": "13", "source": "cyberheal/experience_intelligence + v3/engines", "input": "CompletedWorkflow", "output": "LearningRecord", "timeout_s": 10.0, "fail": "QUEUE_MANUAL_REVIEW"},
    "CommanderAgent": {"id": "14", "source": "v2/cyberheal_v2/orchestrator + v3/orchestrator", "input": "WorkflowQueue", "output": "SupervisedSchedule", "timeout_s": 60.0, "fail": "EMERGENCY_STOP"},
}


def get_canonical_agent_inventory() -> list[dict[str, Any]]:
    """Return exact 14 canonical roles with full capability matrix (zero duplicates)."""
    out: list[dict[str, Any]] = []
    for r in CYBERHEAL_14_ROLES:
        role = r["role"]
        m = _META[role]
        out.append({
            "agent_num": m["id"],
            "agent_id": role,
            "stage": r["stage"],
            "authority": r["authority"],
            "source_location": m["source"],
            "input_contract": m["input"],
            "output_contract": m["output"],
            "timeout_seconds": m["timeout_s"],
            "failure_handling": m["fail"],
            "status": "ACTIVE_GOVERNED_RESEARCH",
            "host_execution_allowed": False,
        })
    return out


AGENT_IDS: frozenset[str] = frozenset(r["role"] for r in CYBERHEAL_14_ROLES)


def register_agent_guard(agent_id: str) -> None:
    """Prevent duplicate or unregistered shadow agent creation."""
    if agent_id in AGENT_IDS:
        raise ValueError(f"DUPLICATE_AGENT_FORBIDDEN: '{agent_id}' already exists in canonical 14-agent registry.")
    raise ValueError(f"UNREGISTERED_AGENT_FORBIDDEN: '{agent_id}' is not an authorized canonical role.")
