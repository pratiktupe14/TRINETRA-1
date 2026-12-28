"""Normalized SQLAlchemy 2.x ORM schema for TRINETRA v3.0 (Phase 9.0C).

Compatible with both PostgreSQL (primary centralized operational DB) and
SQLite (isolated unit/migration testing & offline compatibility).

Evidence-origin separation is enforced via CHECK constraints so simulated
records can never claim physical-host recovery verification.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shield_rca.v3.database.base import V3Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


VALID_ORIGINS_SQL = "evidence_origin IN ('OBSERVATIONAL','SIMULATED','CONTROLLED_FIXTURE','ISOLATED_VM','AUTHORIZED_ENDPOINT','UNKNOWN')"


# A. PLATFORM
class V3PlatformSetting(V3Base):
    __tablename__ = "v3_platform_settings"
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[dict] = mapped_column(JSON, default=dict)
    schema_version: Mapped[str] = mapped_column(String(32), default="3.0.0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)


class V3SchemaVersion(V3Base):
    __tablename__ = "v3_schema_versions"
    revision: Mapped[str] = mapped_column(String(64), primary_key=True)
    description: Mapped[str] = mapped_column(String(256))
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)


# B. IDENTITY & AUTHORIZATION REFERENCES (reuses existing auth, no competing auth system)
class V3RoleRef(V3Base):
    __tablename__ = "v3_role_refs"
    role_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    role_name: Mapped[str] = mapped_column(String(128), unique=True)
    permissions_json: Mapped[list] = mapped_column(JSON, default=list)


class V3PrincipalRef(V3Base):
    __tablename__ = "v3_principal_refs"
    principal_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(128))
    role_id: Mapped[str] = mapped_column(ForeignKey("v3_role_refs.role_id"))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)


# C. ENDPOINT MANAGEMENT
class V3Endpoint(V3Base):
    __tablename__ = "v3_endpoints"
    endpoint_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    hostname_hash: Mapped[str] = mapped_column(String(64), index=True)
    os_family: Mapped[str] = mapped_column(String(64), default="UNKNOWN")
    environment_class: Mapped[str] = mapped_column(String(64), default="AUTHORIZED_ENDPOINT")
    trust_state: Mapped[str] = mapped_column(String(32), default="UNKNOWN")
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)

    incidents: Mapped[list["V3Incident"]] = relationship(back_populates="endpoint")


# D. SECURITY INCIDENTS
class V3Incident(V3Base):
    __tablename__ = "v3_incidents"
    __table_args__ = (
        CheckConstraint(VALID_ORIGINS_SQL, name="valid_origin"),
        Index("ix_v3_incidents_status_sev", "status", "severity"),
    )
    incident_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    legacy_incident_id: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    endpoint_id: Mapped[str | None] = mapped_column(ForeignKey("v3_endpoints.endpoint_id"), nullable=True)
    episode_id: Mapped[str] = mapped_column(String(128), index=True)
    title: Mapped[str] = mapped_column(String(256))
    severity: Mapped[str] = mapped_column(String(32), default="MEDIUM")
    status: Mapped[str] = mapped_column(String(64), default="OPEN")
    evidence_origin: Mapped[str] = mapped_column(String(32), default="OBSERVATIONAL")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)

    endpoint: Mapped["V3Endpoint | None"] = relationship(back_populates="incidents")
    evidence_items: Mapped[list["V3IncidentEvidence"]] = relationship(back_populates="incident")
    workflows: Mapped[list["V3CyberHealWorkflow"]] = relationship(back_populates="incident")


class V3IncidentEvidence(V3Base):
    __tablename__ = "v3_incident_evidence"
    evidence_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    incident_id: Mapped[str] = mapped_column(ForeignKey("v3_incidents.incident_id"), index=True)
    source_domain: Mapped[str] = mapped_column(String(64))
    summary: Mapped[str] = mapped_column(Text)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)

    incident: Mapped["V3Incident"] = relationship(back_populates="evidence_items")


# E. CYBERHEAL ORCHESTRATION
class V3CyberHealWorkflow(V3Base):
    __tablename__ = "v3_cyberheal_workflows"
    workflow_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    incident_id: Mapped[str] = mapped_column(ForeignKey("v3_incidents.incident_id"), index=True)
    correlation_id: Mapped[str] = mapped_column(String(128), index=True)
    current_stage: Mapped[str] = mapped_column(String(64), default="INTAKE")
    status: Mapped[str] = mapped_column(String(64), default="RUNNING")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    incident: Mapped["V3Incident"] = relationship(back_populates="workflows")
    executions: Mapped[list["V3AgentExecution"]] = relationship(back_populates="workflow")
    proposals: Mapped[list["V3ResponseProposal"]] = relationship(back_populates="workflow")


class V3AgentExecution(V3Base):
    __tablename__ = "v3_agent_executions"
    execution_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    workflow_id: Mapped[str] = mapped_column(ForeignKey("v3_cyberheal_workflows.workflow_id"), index=True)
    agent_role: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32))
    duration_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    result_summary_json: Mapped[dict] = mapped_column(JSON, default=dict)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)

    workflow: Mapped["V3CyberHealWorkflow"] = relationship(back_populates="executions")


class V3ResponseProposal(V3Base):
    __tablename__ = "v3_response_proposals"
    proposal_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    workflow_id: Mapped[str] = mapped_column(ForeignKey("v3_cyberheal_workflows.workflow_id"), index=True)
    action_type: Mapped[str] = mapped_column(String(64))
    target_scope: Mapped[str] = mapped_column(String(128))
    plan_sha256: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(32), default="PROPOSED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)

    workflow: Mapped["V3CyberHealWorkflow"] = relationship(back_populates="proposals")


# F. GUARDIAN GOVERNANCE
class V3GuardianDecision(V3Base):
    __tablename__ = "v3_guardian_decisions"
    decision_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    proposal_id: Mapped[str] = mapped_column(ForeignKey("v3_response_proposals.proposal_id"), index=True)
    policy_version: Mapped[str] = mapped_column(String(32), default="4.2.0")
    allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    checks_json: Mapped[dict] = mapped_column(JSON, default=dict)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)


class V3ApprovalRecord(V3Base):
    __tablename__ = "v3_approval_records"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_v3_approval_idem"),)
    approval_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    legacy_approval_id: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    decision_id: Mapped[str | None] = mapped_column(ForeignKey("v3_guardian_decisions.decision_id"), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128))
    actor: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32))
    is_historical_import: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)


# G. RECOVERY & VERIFICATION (strict intervention_id & episode_id correlation)
class V3DefensiveIntervention(V3Base):
    __tablename__ = "v3_defensive_interventions"
    __table_args__ = (
        CheckConstraint(VALID_ORIGINS_SQL, name="valid_origin"),
    )
    intervention_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    episode_id: Mapped[str] = mapped_column(String(128), index=True)
    approval_id: Mapped[str | None] = mapped_column(ForeignKey("v3_approval_records.approval_id"), nullable=True)
    environment_type: Mapped[str] = mapped_column(String(64))
    evidence_origin: Mapped[str] = mapped_column(String(32))
    action_taken: Mapped[str] = mapped_column(String(128))
    state_before_json: Mapped[dict] = mapped_column(JSON, default=dict)
    state_after_json: Mapped[dict] = mapped_column(JSON, default=dict)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)


class V3RecoveryOutcome(V3Base):
    __tablename__ = "v3_recovery_outcomes"
    __table_args__ = (
        CheckConstraint(VALID_ORIGINS_SQL, name="valid_origin"),
        CheckConstraint(
            "NOT (evidence_origin = 'SIMULATED' AND recovery_outcome = 'VERIFIED_RECOVERED')",
            name="no_sim_verified_recovery",
        ),
        CheckConstraint("health_before >= 0.0 AND health_before <= 1.0", name="health_before_range"),
        CheckConstraint("health_after >= 0.0 AND health_after <= 1.0", name="health_after_range"),
    )
    recovery_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    intervention_id: Mapped[str] = mapped_column(ForeignKey("v3_defensive_interventions.intervention_id"), index=True)
    episode_id: Mapped[str] = mapped_column(String(128), index=True)
    evidence_origin: Mapped[str] = mapped_column(String(32))
    recovery_outcome: Mapped[str] = mapped_column(String(64))
    verification_status: Mapped[str] = mapped_column(String(64))
    health_before: Mapped[float] = mapped_column(Float)
    health_after: Mapped[float] = mapped_column(Float)
    recovery_duration_ms: Mapped[float] = mapped_column(Float)
    rollback_status: Mapped[str] = mapped_column(String(32), default="NOT_REQUIRED")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)


# H. RESEARCH & DATASET PROVENANCE
class V3DatasetRef(V3Base):
    __tablename__ = "v3_dataset_refs"
    dataset_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    version: Mapped[str] = mapped_column(String(64), default="UNKNOWN")
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    availability_status: Mapped[str] = mapped_column(String(32))
    training_eligible: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)


class V3ResearchExperiment(V3Base):
    __tablename__ = "v3_research_experiments"
    experiment_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("v3_dataset_refs.dataset_id"), index=True)
    model_name: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="RESEARCH_ONLY")
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)


# I. AUDIT & OPERATIONS
class V3AuditEvent(V3Base):
    __tablename__ = "v3_audit_events"
    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    legacy_seq: Mapped[int | None] = mapped_column(Integer, unique=True, nullable=True)
    incident_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    event_category: Mapped[str] = mapped_column(String(64))
    actor: Mapped[str] = mapped_column(String(128))
    prev_event_hash: Mapped[str] = mapped_column(String(64))
    event_hash: Mapped[str] = mapped_column(String(64), index=True)
    is_historical_import: Mapped[bool] = mapped_column(Boolean, default=False)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)


class V3BackupRecord(V3Base):
    __tablename__ = "v3_backup_records"
    backup_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    provider: Mapped[str] = mapped_column(String(64))
    classification: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64))
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)
