"""Typed versioned constants, safety invariants & lifecycle contracts (Phase 9.8)."""

from __future__ import annotations

from enum import Enum

SCHEMA_VERSION = "incident-intelligence-v3.0"
from shield_rca.v3.core.portable_paths import get_default_dataset_root, get_default_export_root
DEFAULT_DB_PATH = str(get_default_dataset_root() / "12_processed" / "incident_intelligence" / "trinetra_incident_v3.sqlite")
DEFAULT_EXPORT_DIR = str(get_default_export_root("incident_intelligence"))

# Non-negotiable safety posture
SAFE_MODE = True
HOST_DISABLED = True
DESIGN_ONLY_DISABLED = True
COLLECTION_DEFAULT_STATE = "COLLECTION_DISABLED"
SHADOW_DEFAULT_STATE = "SHADOW_RESEARCH_DISABLED"
PRODUCTION_PROMOTION_ENABLED = False
GUARDIAN_REQUIRED = True
REMEDIATION_AUTHORIZED = False
HOST_EXECUTION_ENABLED = False
ACCOUNT_MUTATION_ENABLED = False
AUTO_RETRAIN_ENABLED = False


class EvidenceClass(str, Enum):
    OBSERVED = "OBSERVED"
    DERIVED = "DERIVED"
    INFERRED = "INFERRED"
    SIMULATED = "SIMULATED"
    PREDICTED = "PREDICTED"
    HUMAN_REVIEWED = "HUMAN_REVIEWED"
    UNKNOWN = "UNKNOWN"


class CorrelationOutcome(str, Enum):
    CORRELATED = "CORRELATED"
    POSSIBLY_RELATED = "POSSIBLY_RELATED"
    INDEPENDENT = "INDEPENDENT"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    OUTSIDE_TIME_WINDOW = "OUTSIDE_TIME_WINDOW"
    INCOMPATIBLE_NAMESPACE = "INCOMPATIBLE_NAMESPACE"


class IncidentState(str, Enum):
    NEW = "NEW"
    TRIAGED = "TRIAGED"
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION"
    EVIDENCE_PENDING = "EVIDENCE_PENDING"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    CONFIRMED_BY_REVIEW = "CONFIRMED_BY_REVIEW"
    RESPONSE_PROPOSED = "RESPONSE_PROPOSED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    VERIFICATION_PENDING = "VERIFICATION_PENDING"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"
    FALSE_POSITIVE = "FALSE_POSITIVE"
    BENIGN_EXPECTED = "BENIGN_EXPECTED"
    DUPLICATE = "DUPLICATE"


class SeverityLevel(str, Enum):
    INFORMATIONAL = "INFORMATIONAL"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    UNKNOWN = "UNKNOWN"


class HypothesisStatus(str, Enum):
    OBSERVED_FACT = "OBSERVED_FACT"
    CORRELATED_EVENT = "CORRELATED_EVENT"
    PLAUSIBLE_CAUSE = "PLAUSIBLE_CAUSE"
    VERIFIED_CAUSE = "VERIFIED_CAUSE"
    UNKNOWN_CAUSE = "UNKNOWN_CAUSE"


ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "NEW": frozenset({"TRIAGED", "DUPLICATE", "FALSE_POSITIVE", "BENIGN_EXPECTED", "UNDER_INVESTIGATION"}),
    "TRIAGED": frozenset({"UNDER_INVESTIGATION", "EVIDENCE_PENDING", "REVIEW_REQUIRED", "DUPLICATE", "FALSE_POSITIVE", "BENIGN_EXPECTED"}),
    "UNDER_INVESTIGATION": frozenset({"EVIDENCE_PENDING", "REVIEW_REQUIRED", "CONFIRMED_BY_REVIEW", "RESPONSE_PROPOSED", "FALSE_POSITIVE", "BENIGN_EXPECTED", "RESOLVED"}),
    "EVIDENCE_PENDING": frozenset({"UNDER_INVESTIGATION", "REVIEW_REQUIRED", "BENIGN_EXPECTED", "FALSE_POSITIVE"}),
    "REVIEW_REQUIRED": frozenset({"CONFIRMED_BY_REVIEW", "UNDER_INVESTIGATION", "FALSE_POSITIVE", "BENIGN_EXPECTED", "DUPLICATE"}),
    "CONFIRMED_BY_REVIEW": frozenset({"RESPONSE_PROPOSED", "UNDER_INVESTIGATION", "VERIFICATION_PENDING", "RESOLVED"}),
    "RESPONSE_PROPOSED": frozenset({"AWAITING_APPROVAL", "UNDER_INVESTIGATION", "RESOLVED"}),
    "AWAITING_APPROVAL": frozenset({"VERIFICATION_PENDING", "UNDER_INVESTIGATION", "RESPONSE_PROPOSED", "CLOSED"}),
    "VERIFICATION_PENDING": frozenset({"RESOLVED", "UNDER_INVESTIGATION", "REOPENED"}),
    "RESOLVED": frozenset({"CLOSED", "REOPENED"}),
    "CLOSED": frozenset({"REOPENED"}),
    "REOPENED": frozenset({"TRIAGED", "UNDER_INVESTIGATION", "EVIDENCE_PENDING", "REVIEW_REQUIRED"}),
    "FALSE_POSITIVE": frozenset({"REOPENED", "CLOSED"}),
    "BENIGN_EXPECTED": frozenset({"REOPENED", "CLOSED"}),
    "DUPLICATE": frozenset({"CLOSED", "REOPENED"}),
}

TRANSITIONS_REQUIRING_RATIONALE = frozenset({
    "CONFIRMED_BY_REVIEW", "FALSE_POSITIVE", "BENIGN_EXPECTED", "DUPLICATE",
    "RESOLVED", "CLOSED", "REOPENED", "RESPONSE_PROPOSED", "AWAITING_APPROVAL",
})

TEMPORAL_WINDOWS_SEC: dict[str, int] = {
    "30s": 30,
    "1m": 60,
    "5m": 300,
    "15m": 900,
    "1h": 3600,
    "24h": 86400,
}

SEVERITY_SCORE: dict[str, float] = {
    "INFORMATIONAL": 0.1,
    "LOW": 0.3,
    "MEDIUM": 0.55,
    "HIGH": 0.8,
    "CRITICAL": 1.0,
    "UNKNOWN": 0.25,
}

SEVERITY_WEIGHTS: dict[str, float] = {
    "evidence_strength": 0.22,
    "asset_criticality": 0.18,
    "independent_corroboration": 0.18,
    "service_disruption": 0.15,
    "vuln_context": 0.10,
    "freshness": 0.09,
    "completeness": 0.08,
}

CYBERHEAL_14_ROLES: list[dict[str, str]] = [
    {"role": "IntakeAgent", "stage": "EVIDENCE_INTAKE", "authority": "ADVISORY_ONLY"},
    {"role": "SentinelAgent", "stage": "ANOMALY_EXTRACTION", "authority": "ADVISORY_ONLY"},
    {"role": "ThreatIntelAgent", "stage": "CONTEXT_ENRICHMENT", "authority": "READ_ONLY"},
    {"role": "DiagnosisAgent", "stage": "TRIAGE_AND_DIAGNOSIS", "authority": "ADVISORY_ONLY"},
    {"role": "CausorAgent", "stage": "ROOT_CAUSE_HYPOTHESES", "authority": "ADVISORY_ONLY"},
    {"role": "PlannerAgent", "stage": "INVESTIGATION_PLANNING", "authority": "ADVISORY_ONLY"},
    {"role": "GuardianAgent", "stage": "SAFETY_POLICY_GATE", "authority": "POLICY_DENY_OR_ESCALATE"},
    {"role": "ApprovalGate", "stage": "HUMAN_REVIEW_GATE", "authority": "HUMAN_REQUIRED"},
    {"role": "ExecutorAgent", "stage": "SIMULATION_ONLY_EXECUTION", "authority": "HOST_DISABLED"},
    {"role": "VerifierAgent", "stage": "VERIFICATION_PLANNING", "authority": "READ_ONLY"},
    {"role": "FinalStatusAgent", "stage": "LIFECYCLE_CLOSURE", "authority": "ADVISORY_ONLY"},
    {"role": "ScribeAgent", "stage": "AUDIT_DOCUMENTATION", "authority": "APPEND_ONLY"},
    {"role": "ReflectiveLearningAgent", "stage": "POST_INCIDENT_LEARNING", "authority": "NO_AUTO_RETRAIN"},
    {"role": "CommanderAgent", "stage": "WORKFLOW_COORDINATION", "authority": "BOUNDED_NO_REMEDIATION"},
]
