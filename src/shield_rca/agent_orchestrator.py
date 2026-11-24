"""Autonomous Multi-Agent Incident Response Orchestrator for TRINETRA / CyberHeal AI.

Implements the unified orchestration sequence:
    Predictive Detection
       ↓
    CommanderAgent (Central Orchestrator)
       ↓
    DiagnosisAgent (Alert Normalization & Telemetry Anomaly Extraction)
       ↓
    CausorAgent (Root-Cause Analysis & Dynamic Dependency Attribution)
       ↓
    PlannerAgent (Constrained Remediation & Automated Rollback Generation)
       ↓
    GuardianAgent (Authoritative Safety, Blast Radius & Policy Enforcement)
       ↓
    ApprovalGate (Human-in-the-Loop Authorization & Plan Hash Binding)
       ├── Pending Review → Incident Pauses in PENDING_APPROVAL
       └── Approved / Safe Policy → Continues to Execution
       ↓
    ExecutorAgent (Safe Execution / Simulated Firewall in SAFE_MODE)
       ↓
    VerifierAgent (Evidence-Based Telemetry & Threat Reduction Verification)
       ↓
    FinalStatusAgent (Terminal State Determination: RESOLVED / ESCALATED)
       ↓
    ScribeAgent (Audit Evidence Bundle & Blockchain Verification Hash)
       ↓
    ReflectiveLearningAgent (RLM Feedback Capture & Candidate Retraining Store)

Strict Policy Boundaries:
- SAFE_MODE is strictly enabled by default (no real destructive OS commands).
- GuardianAgent is NEVER bypassed.
- Human approval is bound cryptographically to the exact remediation plan version.
- Offline-first: Operates 100% locally with IncidentApprovalStore and RLMStore.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
import uuid
from typing import Any

from .incident_approval_store import (
    ApprovalRecord,
    ApprovalStatus,
    IncidentRecord,
    IncidentStatus,
    compute_plan_hash,
    incident_approval_store,
)
from .langgraph_core import (
    AgentState,
    BaseAgent,
    CausorAgent,
    EscalationAgent,
    ExecutorAgent,
    GuardianAgent,
    IntakeAgent,
    PlannerAgent,
    ReflectiveLearningAgent,
    ScribeAgent,
    SentinelAgent,
    ThreatIntelAgent,
    VerifierAgent,
)
from .post_verification import PostRemediationVerifier, VerificationStatus
from .rlm_feedback import RLMReflectionEngine, RLMStore

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Specialized Agents
# ---------------------------------------------------------------------------


class DiagnosisAgent(BaseAgent):
    """Combines Intake normalization and Sentinel anomaly extraction."""

    def __init__(self, name: str = "DiagnosisAgent", db_client: Any = None) -> None:
        super().__init__(name, db_client)
        self.intake = IntakeAgent("Intake", db_client)
        self.sentinel = SentinelAgent("Sentinel", db_client)

    def run(self, state: AgentState) -> AgentState:
        self.log(state.incident_id, "Normalizing alert and diagnosing telemetry anomalies.")
        state = self.intake.run(state)
        state = self.sentinel.run(state)

        # Sync details to store
        incident_approval_store.attach_details(
            incident_id=state.incident_id,
            anomalies=state.anomalies,
        )
        return state


class FinalStatusAgent(BaseAgent):
    """Evaluates the verified outcome and determines the terminal incident status."""

    def __init__(self, name: str = "FinalStatusAgent", db_client: Any = None) -> None:
        super().__init__(name, db_client)
        self.escalator = EscalationAgent("Escalator", db_client)

    def run(self, state: AgentState) -> AgentState:
        if state.verification_passed:
            state.status = "RESOLVED"
            self.log(state.incident_id, "Final Status: RESOLVED (Evidence-based verification passed).")
            incident_approval_store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.RESOLVED,
                reason="Remediation verified successfully with evidence",
                actor="FinalStatusAgent",
            )
        elif state.status == "REJECTED":
            self.log(state.incident_id, "Final Status: REJECTED (Remediation plan rejected by SOC operator).")
            incident_approval_store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.REJECTED,
                reason=state.rejection_reason or "Operator rejected plan",
                actor="FinalStatusAgent",
            )
        elif state.retry_count >= state.max_retries:
            state.status = "ESCALATED_FINAL"
            self.log(state.incident_id, "Final Status: ESCALATED_FINAL (Maximum retry attempts exhausted).")
            incident_approval_store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.ESCALATED,
                reason="Max retries reached without verified recovery",
                actor="FinalStatusAgent",
            )
        else:
            state = self.escalator.run(state)
            incident_approval_store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.ESCALATED,
                reason="Verification failed, escalated to operator",
                actor="FinalStatusAgent",
            )
        return state


class ApprovalGate:
    """Evaluates whether an incident requires human SOC approval or can proceed."""

    def __init__(self, approval_store=None) -> None:
        self.store = approval_store or incident_approval_store

    def evaluate_gate(self, state: AgentState) -> tuple[bool, ApprovalRecord | None]:
        """Evaluate if the remediation plan requires human authorization.

        Returns:
            (can_proceed_immediately, approval_record_if_pending)
        """
        # 1. Guardian rejection always stops automated execution
        if not state.guardian_approved:
            return False, None

        # 2. Check if the trigger decision was explicitly HUMAN_REVIEW
        is_human_review = False
        if state.trigger_decision:
            decision_type = state.trigger_decision.get("decision", "")
            if decision_type == "HUMAN_REVIEW":
                is_human_review = True

        # 3. Check for policy triggers (e.g. Critical Asset or unknown action safety)
        is_critical = state.asset_criticality in ("HIGH", "CRITICAL")
        is_unsafe = state.action_safety in ("RESTRICTED", "UNSAFE", "UNKNOWN")

        requires_human = is_human_review or (is_critical and is_unsafe)

        if requires_human:
            plan_hash = compute_plan_hash(state.remediation_plan)
            state.plan_hash = plan_hash
            state.requires_human_approval = True
            state.status = "PENDING_APPROVAL"

            target_ip = state.normalized_alert.get("ip") or state.remediation_plan[0].get("target", "unknown")

            approval_rec = self.store.create_approval_request(
                incident_id=state.incident_id,
                remediation_plan=state.remediation_plan,
                rollback_plan=state.rollback_plan,
                risk_score=state.trajectory_risk_score,
                predicted_stage=state.attack_stage,
                target_ip=target_ip,
                guardian_assessment={
                    "approved": state.guardian_approved,
                    "risk_score": state.risk_score,
                    "confidence": state.confidence_score,
                },
                reasons=state.predictive_reasons or ["Predictive threat flagged for SOC review"],
                blocking_reasons=state.predictive_blocking_reasons or [],
                ttl_seconds=900.0,
            )
            state.approval_id = approval_rec.id
            state.approval_status = approval_rec.status.value
            return False, approval_rec

        # Otherwise, AUTO_TRIGGER with safe action permitted
        state.requires_human_approval = False
        state.approval_status = "AUTO_APPROVED"
        return True, None


# ---------------------------------------------------------------------------
# Central Commander Orchestrator
# ---------------------------------------------------------------------------


class CommanderAgent:
    """Central orchestrator governing TRINETRA / CyberHeal autonomous response."""

    def __init__(self, db_client: Any = None) -> None:
        self.db = db_client
        self.diagnosis = DiagnosisAgent("DiagnosisAgent", db_client)
        self.causor = CausorAgent("CausorAgent", db_client)
        self.threat_intel = ThreatIntelAgent("ThreatIntelAgent", db_client)
        self.planner = PlannerAgent("PlannerAgent", db_client)
        self.guardian = GuardianAgent("GuardianAgent", db_client)
        self.approval_gate = ApprovalGate()
        self.executor = ExecutorAgent("ExecutorAgent", db_client)
        self.verifier = VerifierAgent("VerifierAgent", db_client)
        self.final_status = FinalStatusAgent("FinalStatusAgent", db_client)
        self.scribe = ScribeAgent("ScribeAgent", db_client)
        self.rlm = ReflectiveLearningAgent("ReflectiveLearningAgent", db_client)
        self.store = incident_approval_store

    def log(self, incident_id: str, message: str) -> None:
        logger.info("[CommanderAgent] [%s] %s", incident_id, message)
        self.store.add_log(incident_id, "CommanderAgent", message)

    async def initiate_response(self, initial_state: AgentState) -> AgentState:
        """Start the autonomous response workflow from a predictive or reactive trigger.

        Executes up to the ApprovalGate. If approved automatically, continues through
        execution and verification. If human review is required, pauses in PENDING_APPROVAL.
        """
        state = initial_state
        self.log(state.incident_id, f"Initiating incident response orchestration (Type: {state.incident_type}).")

        # 1. Register incident in store if not already present
        if not self.store.get_incident(state.incident_id):
            target_ip = state.alert_payload.get("ip", "unknown")
            self.store.create_incident(
                incident_id=state.incident_id,
                title=state.alert_payload.get("title", f"{state.incident_type} Threat: {state.attack_stage}"),
                severity=state.alert_payload.get("severity", "HIGH"),
                incident_type=state.incident_type,
                target_ip=target_ip,
                trace_id=state.alert_payload.get("trace_id"),
                risk_score=state.trajectory_risk_score,
                predicted_stage=state.attack_stage,
                status=IncidentStatus.INVESTIGATING,
            )

        # 2. Diagnosis (Intake & Sentinel)
        state.current_step = "DIAGNOSIS"
        self.log(state.incident_id, "Step 1: Running DiagnosisAgent.")
        state = self.diagnosis.run(state)
        await asyncio.sleep(0.05)

        # 3. Threat Intel & Causor RCA
        state.current_step = "RCA"
        self.log(state.incident_id, "Step 2: Running CausorAgent (RCA & Dependency Graph).")
        # Offline-safe threat intel
        try:
            state = self.threat_intel.run(state)
        except Exception as exc:
            self.log(state.incident_id, f"Threat intel skipped (offline mode): {exc}")
        state = self.causor.run(state)
        self.store.attach_details(
            incident_id=state.incident_id,
            root_causes=[state.root_cause] if state.root_cause else [],
        )
        await asyncio.sleep(0.05)

        # 4. Remediation Planning
        state.current_step = "PLANNING"
        self.log(state.incident_id, "Step 3: Running PlannerAgent.")
        state = self.planner.run(state)
        await asyncio.sleep(0.05)

        # 5. Guardian Safety Evaluation
        state.current_step = "GUARDIAN_CHECK"
        self.log(state.incident_id, "Step 4: Running GuardianAgent Safety Gate.")
        state = self.guardian.run(state)
        await asyncio.sleep(0.05)

        # If Guardian rejected, route to RLM retry or terminal escalation
        if not state.guardian_approved:
            self.log(state.incident_id, "GuardianAgent rejected plan. Invoking ReflectiveLearningAgent.")
            state = self.rlm.run(state)
            state = self.final_status.run(state)
            state = self.scribe.run(state)
            return state

        # 6. Approval Gate
        state.current_step = "APPROVAL_GATE"
        can_proceed, approval_rec = self.approval_gate.evaluate_gate(state)

        if not can_proceed:
            # Plan paused for human approval
            self.log(
                state.incident_id,
                f"Step 5: Incident paused for human approval (Approval ID: {approval_rec.id if approval_rec else 'N/A'}).",
            )
            state.current_step = "PENDING_APPROVAL"
            self.store.attach_details(
                incident_id=state.incident_id,
                remediation_plan=state.remediation_plan,
                rollback_plan=state.rollback_plan,
            )
            return state

        # 7. Automated Execution & Verification Pipeline
        return await self._execute_and_verify(state)

    async def resume_after_approval(
        self,
        approval_id: str,
        operator_id: str,
        state: AgentState,
    ) -> AgentState:
        """Resume execution after human approval is recorded in the store."""
        approval_rec = self.store.get_approval(approval_id)
        if not approval_rec:
            raise KeyError(f"Approval {approval_id} not found")

        if approval_rec.status != ApprovalStatus.APPROVED:
            raise ValueError(f"Approval {approval_id} is not APPROVED (status: {approval_rec.status.value})")

        self.log(state.incident_id, f"Resuming workflow following human authorization by '{operator_id}'.")
        state.approved_by = operator_id
        state.approval_status = "APPROVED"
        state.current_step = "EXECUTION"

        return await self._execute_and_verify(state)

    async def handle_rejection(
        self,
        approval_id: str,
        operator_id: str,
        reason: str,
        state: AgentState,
    ) -> AgentState:
        """Handle human operator rejection of proposed remediation plan."""
        self.log(state.incident_id, f"Remediation plan rejected by operator '{operator_id}': {reason}")
        state.status = "REJECTED"
        state.rejection_reason = reason
        state.approval_status = "REJECTED"

        # Reflect on rejected proposal in RLM
        state = self.rlm.run(state)
        # Rejection is terminal: restore REJECTED status so FinalStatusAgent records correct terminal state
        state.status = "REJECTED"
        state = self.final_status.run(state)
        state = self.scribe.run(state)
        return state

    async def _execute_and_verify(self, state: AgentState) -> AgentState:
        """Internal execution, evidence verification, and terminal finalization."""
        # 1. Execution
        state.current_step = "EXECUTION"
        self.log(state.incident_id, "Step 6: Running ExecutorAgent (SAFE_MODE active).")
        state = self.executor.run(state)
        self.store.attach_details(
            incident_id=state.incident_id,
            execution_results=state.execution_results,
        )
        await asyncio.sleep(0.05)

        # 2. Evidence-Based Verification
        state.current_step = "VERIFICATION"
        self.log(state.incident_id, "Step 7: Running VerifierAgent.")
        state = self.verifier.run(state)
        self.store.attach_details(
            incident_id=state.incident_id,
            verification_report=state.verification_report,
        )
        await asyncio.sleep(0.05)

        # 3. Final Status Determination
        state.current_step = "FINAL_STATUS"
        self.log(state.incident_id, "Step 8: Running FinalStatusAgent.")
        state = self.final_status.run(state)
        await asyncio.sleep(0.05)

        # 4. RLM Learning Record Capture
        state.current_step = "RLM_CAPTURE"
        self.log(state.incident_id, "Step 9: Capturing RLM learning feedback.")
        if state.verification_passed:
            state = self.rlm.run_successful_reflection(state)
        else:
            state = self.rlm.run(state)
        self.store.attach_details(
            incident_id=state.incident_id,
            learning_record=state.learning_record,
        )
        await asyncio.sleep(0.05)

        # 5. Scribe Audit & Blockchain Anchor
        state.current_step = "SCRIBE"
        self.log(state.incident_id, "Step 10: Running ScribeAgent (Audit & Blockchain Anchor).")
        state = self.scribe.run(state)

        state.current_step = "COMPLETED"
        self.log(state.incident_id, f"Incident workflow complete. Final Status: {state.status}")
        return state


# Global orchestrator singleton
commander_agent = CommanderAgent()
