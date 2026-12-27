"""Autonomous Multi-Agent Incident Response Orchestrator for TRINETRA / CyberHeal AI (Phase 4.2).

Enforces deterministic transitions, structured agent execution telemetry inside SQLite,
WebSocket lifecycle event broadcasts, authoritative Guardian safety gates, bound ApprovalGate
interruption/resumption, simulation-only execution, TRR verification, and simulated rollback.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import time
import uuid
from typing import Any

from .cyberheal.guardian_engine import GuardianDecisionType
from .cyberheal.lab_executor import lab_executor_adapter
from .cyberheal.simulation_env import safe_simulation_env
from .execution_fence import (
    TERMINAL_OR_HALTED_INCIDENT_STATUSES,
    StaleExecutionError,
    execution_fence,
)
from .incident_approval_store import (
    ApprovalRecord,
    ApprovalStatus,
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
from .streaming import MonitoringEventType, live_monitoring_service

logger = logging.getLogger(__name__)


_DOWNSTREAM_DESTINATIONS: dict[str, str] = {
    "DiagnosisAgent": "ThreatIntelAgent",
    "ThreatIntelAgent": "CausorAgent",
    "CausorAgent": "PlannerAgent",
    "PlannerAgent": "GuardianAgent",
    "GuardianAgent": "ApprovalGate/ExecutorAgent",
    "ExecutorAgent": "VerifierAgent",
    "VerifierAgent": "FinalStatusAgent",
    "FinalStatusAgent": "ReflectiveLearningAgent",
    "ReflectiveLearningAgent": "ScribeAgent",
    "ScribeAgent": "SQLiteAuditChain",
    "Escalator": "SOCOperatorEscalation",
}


def _build_agent_io_refs(agent_name: str, state: AgentState, downstream: str) -> tuple[dict[str, Any], dict[str, Any]]:
    in_ref: dict[str, Any] = {
        "current_step": state.current_step,
        "incident_type": state.incident_type,
        "attack_stage": state.attack_stage,
        "risk_score": round(float(state.trajectory_risk_score or 0.0), 4),
        "anomalies_count": len(state.anomalies or []),
        "evidence_count": len(state.evidence_items or []),
        "execution_mode": getattr(state, "execution_mode", "SIMULATION"),
    }
    out_ref: dict[str, Any] = {
        "status": state.status,
        "confidence": round(float(state.confidence_score or 0.0), 4),
        "downstream_destination": downstream,
    }
    if agent_name == "DiagnosisAgent":
        out_ref.update({"diagnosis_status": state.diagnosis_status, "anomalies_count": len(state.anomalies or [])})
    elif agent_name == "ThreatIntelAgent":
        ti = state.threat_intel or {}
        out_ref.update({"ioc_matched": bool(ti.get("ioc_match") or ti.get("matched")), "reputation": ti.get("reputation")})
    elif agent_name == "CausorAgent":
        rc = state.root_cause or {}
        out_ref.update({"root_cause_hypothesis": str(rc.get("hypothesis") or rc.get("summary") or "")[:160], "mitre_mapping": rc.get("mitre_attack")})
    elif agent_name == "PlannerAgent":
        prop = state.response_proposal or {}
        out_ref.update({"proposal_id": prop.get("proposal_id"), "action_type": prop.get("action_type"), "plan_steps": len(state.remediation_plan or [])})
    elif agent_name == "GuardianAgent":
        gdec = state.guardian_decision_record or {}
        out_ref.update({"guardian_approved": bool(state.guardian_approved), "final_decision": gdec.get("final_decision"), "requires_human_approval": bool(state.requires_human_approval)})
    elif agent_name == "ExecutorAgent":
        out_ref.update({"executions_count": len(state.execution_results or []), "statuses": [er.get("simulation_status") for er in (state.execution_results or [])]})
    elif agent_name == "VerifierAgent":
        vr = state.verification_report or {}
        out_ref.update({"verification_passed": bool(state.verification_passed), "verification_status": vr.get("status"), "trr": vr.get("threat_reduction_ratio")})
    elif agent_name == "FinalStatusAgent":
        out_ref.update({"final_incident_status": state.status, "escalated": bool(state.escalated)})
    elif agent_name == "ReflectiveLearningAgent":
        lr = state.learning_record or {}
        out_ref.update({"learning_id": lr.get("learning_id"), "recommendation": state.learning_recommendation, "retry_count": state.retry_count})
    elif agent_name == "ScribeAgent":
        out_ref.update({"archived_status": state.status, "audit_recorded": True})
    return in_ref, out_ref


def _emit_ws(event_type: MonitoringEventType, payload: dict[str, Any], severity: str = "INFO") -> None:
    try:
        live_monitoring_service._broadcast_event(event_type, payload, severity=severity)
    except Exception:
        pass


class DiagnosisAgent(BaseAgent):
    """Combines Intake normalization and Sentinel anomaly extraction."""

    def __init__(self, name: str = "DiagnosisAgent", db_client: Any = None, store: Any = None) -> None:
        super().__init__(name, db_client)
        self.intake = IntakeAgent("Intake", db_client)
        self.sentinel = SentinelAgent("Sentinel", db_client)
        self._store = store

    def run(self, state: AgentState) -> AgentState:
        self.log(state.incident_id, "Normalizing alert and diagnosing telemetry anomalies.")
        state = self.intake.run(state)
        state = self.sentinel.run(state)
        (self._store or incident_approval_store).attach_details(
            incident_id=state.incident_id,
            anomalies=state.anomalies,
        )
        return state


class FinalStatusAgent(BaseAgent):
    """Evaluates verification, Guardian block, or rejection to determine honest final status."""

    def __init__(self, name: str = "FinalStatusAgent", db_client: Any = None, store: Any = None) -> None:
        super().__init__(name, db_client)
        self.escalator = EscalationAgent("Escalator", db_client)
        self._store = store

    def run(self, state: AgentState) -> AgentState:
        store = self._store or incident_approval_store
        v_rep = state.verification_report or {}
        v_status = str(v_rep.get("status") or "")
        any_failed_exec = any(
            er.get("simulation_status") in ("FAILED_SIMULATED", "FAILED_LAB_ISOLATED", "REJECTED_PREFLIGHT", "FAILED")
            for er in state.execution_results
        )

        if state.verification_passed:
            is_lab = str(getattr(state, "execution_mode", "SIMULATION") or "SIMULATION").upper() == "ISOLATED_LAB"
            state.status = "RESOLVED"
            outcome = (
                "Independent laboratory verification passed (host SAFE_MODE=True preserved)"
                if is_lab
                else "Response simulation verified in isolated SAFE_MODE control plane"
            )
            self.log(state.incident_id, f"Final Status: RESOLVED ({outcome}).")
            store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.RESOLVED,
                reason=outcome,
                actor="FinalStatusAgent",
                final_outcome=outcome,
                enforce_fsm=False,
            )
        elif not state.guardian_approved and state.guardian_decision_record:
            reason = state.guardian_decision_record.get("blocking_reason") or "Blocked by Guardian safety policy"
            state.status = "BLOCKED_BY_GUARDIAN"
            self.log(state.incident_id, f"Final Status: BLOCKED_BY_GUARDIAN ({reason}).")
            store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.BLOCKED_BY_GUARDIAN,
                reason=f"Response blocked by Guardian: {reason}",
                actor="FinalStatusAgent",
                final_outcome=f"Response blocked by Guardian: {reason}",
                enforce_fsm=False,
            )
        elif state.status == "REJECTED":
            outcome = f"Response rejected by reviewer: {state.rejection_reason or 'No reason supplied'}"
            self.log(state.incident_id, f"Final Status: REJECTED ({outcome}).")
            store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.REJECTED,
                reason=outcome,
                actor="FinalStatusAgent",
                final_outcome=outcome,
                enforce_fsm=False,
            )
        elif any_failed_exec:
            outcome = "Simulation failed during execution; verification withheld"
            state.status = "SIMULATION_FAILED"
            self.log(state.incident_id, "Final Status: SIMULATION_FAILED.")
            store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.SIMULATION_FAILED,
                reason=outcome,
                actor="FinalStatusAgent",
                final_outcome=outcome,
                enforce_fsm=False,
            )
        elif v_status in ("INCONCLUSIVE", "INSUFFICIENT_POST_RESPONSE_EVIDENCE"):
            outcome = "Verification inconclusive due to missing/immutable post-response evidence"
            state.status = "VERIFICATION_INCONCLUSIVE"
            self.log(state.incident_id, "Final Status: VERIFICATION_INCONCLUSIVE.")
            store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.VERIFICATION_INCONCLUSIVE,
                reason=outcome,
                actor="FinalStatusAgent",
                final_outcome=outcome,
                enforce_fsm=False,
            )
        elif state.retry_count >= state.max_retries:
            state.status = "ESCALATED_FINAL"
            outcome = "Maximum retry attempts exhausted; escalated to SOC operator"
            self.log(state.incident_id, "Final Status: ESCALATED_FINAL.")
            store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.ESCALATED,
                reason=outcome,
                actor="FinalStatusAgent",
                final_outcome=outcome,
                enforce_fsm=False,
            )
        else:
            state = self.escalator.run(state)
            store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.ESCALATED,
                reason="Verification failed; escalated to operator",
                actor="FinalStatusAgent",
                final_outcome="Verification failed; escalated to operator",
                enforce_fsm=False,
            )
        return state


class ApprovalGate:
    """Evaluates whether an incident requires human SOC approval or can proceed in SAFE_MODE."""

    def __init__(self, approval_store=None) -> None:
        self.store = approval_store or incident_approval_store

    def evaluate_gate(self, state: AgentState) -> tuple[bool, ApprovalRecord | None]:
        # 1. Guardian veto ALWAYS halts execution and prevents approval creation
        if not state.guardian_approved:
            return False, None

        gdec = state.guardian_decision_record or {}
        dec_name = gdec.get("final_decision", "")

        is_human_review = bool(
            (state.trigger_decision or {}).get("decision") == "HUMAN_REVIEW"
            or dec_name == GuardianDecisionType.REQUIRE_HUMAN_APPROVAL.value
        )
        is_critical = state.asset_criticality in ("HIGH", "CRITICAL")
        is_unsafe = state.action_safety in ("RESTRICTED", "UNSAFE", "UNKNOWN")
        requires_human = is_human_review or (is_critical and is_unsafe)

        if requires_human:
            plan_hash = compute_plan_hash(state.remediation_plan)
            state.plan_hash = plan_hash
            state.requires_human_approval = True
            state.status = "PENDING_APPROVAL"

            target_ip = (state.normalized_alert or {}).get("ip") or (
                state.remediation_plan[0].get("target", "unknown") if state.remediation_plan else "unknown"
            )
            prop_id = (state.response_proposal or {}).get("proposal_id")
            prop_ver = int((state.response_proposal or {}).get("proposal_version", 1))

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
                    "final_decision": dec_name or "REQUIRE_HUMAN_APPROVAL",
                    "policy_version": gdec.get("policy_version", "4.2.0"),
                    "blast_radius": state.blast_radius_assessment,
                },
                reasons=state.predictive_reasons or [gdec.get("explanation", "SOC authorization required")],
                blocking_reasons=state.predictive_blocking_reasons or [],
                ttl_seconds=900.0,
                plan_version=prop_ver,
                proposal_id=prop_id,
            )
            state.approval_id = approval_rec.id
            state.approval_status = approval_rec.status.value
            _emit_ws(
                MonitoringEventType.APPROVAL_REQUESTED,
                {"incident_id": state.incident_id, "approval_id": approval_rec.id, "target_ip": target_ip},
                severity="WARNING",
            )
            return False, approval_rec

        state.requires_human_approval = False
        state.approval_status = "AUTO_APPROVED"
        return True, None


class CommanderAgent:
    """Central orchestrator governing TRINETRA / CyberHeal autonomous investigation & response."""

    def __init__(self, db_client: Any = None, store: Any = None) -> None:
        self.db = db_client
        self.store = store or incident_approval_store
        self.diagnosis = DiagnosisAgent("DiagnosisAgent", db_client, store=store)
        self.causor = CausorAgent("CausorAgent", db_client)
        self.threat_intel = ThreatIntelAgent("ThreatIntelAgent", db_client)
        self.planner = PlannerAgent("PlannerAgent", db_client)
        self.guardian = GuardianAgent("GuardianAgent", db_client)
        self.approval_gate = ApprovalGate(store)
        self.executor = ExecutorAgent("ExecutorAgent", db_client)
        self.verifier = VerifierAgent("VerifierAgent", db_client)
        self.final_status = FinalStatusAgent("FinalStatusAgent", db_client, store=store)
        self.scribe = ScribeAgent("ScribeAgent", db_client)
        self.rlm = ReflectiveLearningAgent("ReflectiveLearningAgent", db_client)
        self._resume_locks: dict[str, asyncio.Lock] = {}

    def log(self, incident_id: str, message: str) -> None:
        logger.info("[CommanderAgent] [%s] %s", incident_id, message)
        self.store.add_log(incident_id, "CommanderAgent", message)

    def _run_agent_tracked(
        self,
        agent: BaseAgent,
        state: AgentState,
        step_order: int,
        timeout_s: float = 15.0,
        enforce_fence: bool = True,
    ) -> AgentState:
        """Execute a deterministic agent with SQLite timing, execution fencing, and WS broadcast."""
        t0 = time.time()
        raw_timeout = getattr(state, "agent_timeout_s", None)
        eff_timeout = float(raw_timeout if raw_timeout is not None else timeout_s)
        lease = execution_fence.issue_lease(state.incident_id, step_order, eff_timeout) if enforce_fence else None
        downstream = _DOWNSTREAM_DESTINATIONS.get(agent.name, "CyberHealPipeline")
        req_in_ref, _ = _build_agent_io_refs(agent.name, state, downstream)

        _emit_ws(
            MonitoringEventType.AGENT_EXECUTION_STARTED,
            {"incident_id": state.incident_id, "agent": agent.name, "step_order": step_order},
        )
        worker_state = state.model_copy(deep=True)
        worker_state.execution_token = lease.token if lease else None

        pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            fut = pool.submit(agent.run, worker_state)
            try:
                result_state = fut.result(timeout=eff_timeout)
            except concurrent.futures.TimeoutError as t_exc:
                t1 = time.time()
                if lease is not None:
                    execution_fence.cancel(lease.token, reason="TIMEOUT", timed_out=True)
                execution_fence.mark_incident_terminal(state.incident_id, "ESCALATED")
                pool.shutdown(wait=False, cancel_futures=True)
                self.store.db.record_agent_execution(
                    incident_id=state.incident_id,
                    agent_id=agent.name,
                    status="TIMEOUT",
                    step_order=step_order,
                    input_ref=req_in_ref,
                    output_ref={"status": "TIMEOUT", "downstream_destination": "EscalationFailClosed", "timeout_s": eff_timeout},
                    started_ts=t0,
                    ended_ts=t1,
                    retry_attempt=state.retry_count,
                    decision_reason=f"{agent.name} timed out after {eff_timeout:.2f}s (fenced & fail-closed)",
                    error_info=f"TimeoutError: exceeded {eff_timeout:.2f}s limit; late result fenced",
                )
                _emit_ws(
                    MonitoringEventType.AGENT_EXECUTION_FAILED,
                    {"incident_id": state.incident_id, "agent": agent.name, "error": f"TIMEOUT>{eff_timeout:.2f}s"},
                    severity="HIGH",
                )
                raise TimeoutError(f"Agent '{agent.name}' exceeded timeout {eff_timeout:.2f}s") from t_exc

            pool.shutdown(wait=False)
            if lease is not None:
                ok_commit, commit_reason = execution_fence.validate_and_commit(
                    lease.token,
                    state.incident_id,
                    store=self.store,
                )
                if not ok_commit:
                    t1 = time.time()
                    self.store.db.record_agent_execution(
                        incident_id=state.incident_id,
                        agent_id=agent.name,
                        status="STALE_DISCARDED",
                        step_order=step_order,
                        input_ref=req_in_ref,
                        output_ref={"status": "STALE_DISCARDED", "downstream_destination": "DiscardedByFence", "reason": commit_reason},
                        started_ts=t0,
                        ended_ts=t1,
                        retry_attempt=state.retry_count,
                        decision_reason=f"Discarded late/stale result from {agent.name} ({commit_reason})",
                        error_info=commit_reason,
                    )
                    raise StaleExecutionError(f"Late result discarded for {agent.name}: {commit_reason}")

            t1 = time.time()
            done_in_ref, done_out_ref = _build_agent_io_refs(agent.name, result_state, downstream)
            self.store.db.record_agent_execution(
                incident_id=result_state.incident_id,
                agent_id=agent.name,
                status="COMPLETED",
                step_order=step_order,
                input_ref=done_in_ref,
                output_ref=done_out_ref,
                started_ts=t0,
                ended_ts=t1,
                retry_attempt=result_state.retry_count,
                decision_reason=f"Completed {agent.name} at step {result_state.current_step}",
            )
            _emit_ws(
                MonitoringEventType.AGENT_EXECUTION_COMPLETED,
                {"incident_id": result_state.incident_id, "agent": agent.name, "duration_ms": round((t1 - t0) * 1000.0, 2)},
            )
            return result_state
        except (TimeoutError, StaleExecutionError):
            pool.shutdown(wait=False, cancel_futures=True)
            raise
        except Exception as exc:
            pool.shutdown(wait=False)
            if lease is not None:
                execution_fence.cancel(lease.token, reason="FAILED")
            t1 = time.time()
            self.store.db.record_agent_execution(
                incident_id=state.incident_id,
                agent_id=agent.name,
                status="FAILED",
                step_order=step_order,
                input_ref=req_in_ref,
                output_ref={"status": "FAILED", "downstream_destination": "ErrorHandler", "error": str(exc)[:200]},
                started_ts=t0,
                ended_ts=t1,
                retry_attempt=state.retry_count,
                decision_reason=f"{agent.name} failed safely",
                error_info=str(exc),
            )
            _emit_ws(
                MonitoringEventType.AGENT_EXECUTION_FAILED,
                {"incident_id": state.incident_id, "agent": agent.name, "error": str(exc)},
                severity="HIGH",
            )
            raise

    async def initiate_response(self, initial_state: AgentState) -> AgentState:
        state = initial_state
        self.log(state.incident_id, f"Initiating CyberHeal investigation (Type: {state.incident_type}).")

        execution_fence.clear_incident_fence(state.incident_id)
        existing_inc = self.store.get_incident(state.incident_id)
        if not existing_inc:
            target_ip = state.alert_payload.get("ip") or state.alert_payload.get("target_ip") or "unknown"
            source_ip = state.alert_payload.get("source_ip") or state.alert_payload.get("src_ip")
            ap_meta = dict(state.alert_payload.get("metadata") or {})
            ap_meta.setdefault("source", state.alert_payload.get("source", "CyberHealOrchestrator"))
            ap_meta.setdefault("asset_criticality", state.asset_criticality)
            ap_meta.setdefault("historical_replay_mode", bool(state.historical_replay_mode))
            model_prov = dict(state.alert_payload.get("model_provenance") or {})
            if not model_prov:
                model_prov = {
                    "model_version": "experimental_unpromoted" if state.is_experimental_model else "production_residual_mlp",
                    "calibration_status": "SHADOW_CALIBRATED" if state.is_experimental_model else "PRODUCTION_ACTIVE",
                    "ood_status": "OOD_DETECTED" if state.ood_detected else ("ABSTAINED" if state.abstention_status else "IN_DISTRIBUTION"),
                    "domain_compatibility": state.domain_compatibility or ("COMPATIBLE_280D" if not state.is_experimental_model else "RESEARCH_SHADOW"),
                }
            self.store.create_incident(
                incident_id=state.incident_id,
                title=state.alert_payload.get("title", f"{state.incident_type} Threat: {state.attack_stage}"),
                severity=state.alert_payload.get("severity", "HIGH"),
                incident_type=state.incident_type,
                source_ip=source_ip,
                target_ip=target_ip,
                trace_id=state.alert_payload.get("trace_id"),
                risk_score=state.trajectory_risk_score,
                predicted_stage=state.attack_stage,
                status=IncidentStatus.INVESTIGATING,
                description=state.alert_payload.get("description"),
                metadata=ap_meta,
                source_replay_session=state.alert_payload.get("replay_session_id"),
                model_provenance=model_prov,
            )
            _emit_ws(
                MonitoringEventType.INCIDENT_CREATED,
                {"incident_id": state.incident_id, "target_ip": target_ip, "stage": state.attack_stage},
                severity="WARNING",
            )
        elif existing_inc.status.value in TERMINAL_OR_HALTED_INCIDENT_STATUSES:
            execution_fence.mark_incident_terminal(state.incident_id, existing_inc.status.value)
            state.status = existing_inc.status.value
            return state

        try:
            # 1. Diagnosis (Intake + Sentinel)
            state.current_step = "DIAGNOSIS"
            state = self._run_agent_tracked(self.diagnosis, state, step_order=1)
            await asyncio.sleep(0.01)

            # 2. Threat Intel + Causor RCA
            state.current_step = "RCA"
            state = self._run_agent_tracked(self.threat_intel, state, step_order=2)
            state = self._run_agent_tracked(self.causor, state, step_order=3)
            self.store.attach_details(
                incident_id=state.incident_id,
                root_causes=[state.root_cause] if state.root_cause else [],
            )
            await asyncio.sleep(0.01)

            # 3. Planner
            state.current_step = "PLANNING"
            state = self._run_agent_tracked(self.planner, state, step_order=4)
            self.store.attach_details(
                incident_id=state.incident_id,
                remediation_plan=state.remediation_plan,
                rollback_plan=state.rollback_plan,
            )
            _emit_ws(
                MonitoringEventType.PROPOSAL_CREATED,
                {"incident_id": state.incident_id, "proposal": state.response_proposal},
            )
            await asyncio.sleep(0.01)

            # 4. Authoritative Guardian Gate
            state.current_step = "GUARDIAN_CHECK"
            state = self._run_agent_tracked(self.guardian, state, step_order=5)
            _emit_ws(
                MonitoringEventType.GUARDIAN_DECISION,
                {"incident_id": state.incident_id, "decision": state.guardian_decision_record},
                severity="WARNING" if not state.guardian_approved else "INFO",
            )
            await asyncio.sleep(0.01)
        except (TimeoutError, StaleExecutionError) as t_err:
            self.log(state.incident_id, f"FAIL_CLOSED | {t_err}; halting workflow and escalating to SOC operator.")
            state.guardian_approved = False
            state.escalated = True
            state.status = "ESCALATED"
            execution_fence.mark_incident_terminal(state.incident_id, "ESCALATED")
            try:
                self.store.update_incident_status(
                    incident_id=state.incident_id,
                    new_status=IncidentStatus.ESCALATED,
                    reason=str(t_err),
                    actor="CommanderTimeoutGuard",
                    final_outcome=f"Agent timeout/stale fence fail-closed: {t_err}",
                    enforce_fsm=False,
                )
            except Exception:
                pass
            state.agent_timeout_s = None
            state = self._run_agent_tracked(self.scribe, state, step_order=9, timeout_s=15.0, enforce_fence=False)
            return state

        if not state.guardian_approved:
            self.log(state.incident_id, "GuardianAgent blocked plan. Routing to FinalStatusAgent & RLM.")
            state = self._run_agent_tracked(self.final_status, state, step_order=6)
            state = self._run_agent_tracked(self.rlm, state, step_order=7)
            self.store.attach_details(
                incident_id=state.incident_id,
                learning_record=state.learning_record,
            )
            state = self._run_agent_tracked(self.scribe, state, step_order=8)
            return state

        # 5. Approval Gate
        state.current_step = "APPROVAL_GATE"
        can_proceed, approval_rec = self.approval_gate.evaluate_gate(state)
        if not can_proceed:
            self.log(
                state.incident_id,
                f"Incident paused in PENDING_APPROVAL (Approval ID: {approval_rec.id if approval_rec else 'N/A'}).",
            )
            state.current_step = "PENDING_APPROVAL"
            return state

        return await self._execute_and_verify(state)

    async def resume_after_approval(
        self,
        approval_id: str,
        operator_id: str,
        state: Optional[AgentState] = None,
    ) -> AgentState:
        lock = self._resume_locks.setdefault(approval_id, asyncio.Lock())
        async with lock:
            return await self._resume_after_approval_locked(approval_id, operator_id, state)

    async def _resume_after_approval_locked(
        self,
        approval_id: str,
        operator_id: str,
        state: Optional[AgentState] = None,
    ) -> AgentState:
        approval_rec = self.store.get_approval(approval_id)
        if not approval_rec:
            raise KeyError(f"Approval {approval_id} not found")
        if approval_rec.status != ApprovalStatus.APPROVED:
            raise ValueError(f"Approval {approval_id} is not APPROVED (status: {approval_rec.status.value})")
        if isinstance(approval_rec.guardian_assessment, dict) and (
            approval_rec.guardian_assessment.get("approved") is False
            or approval_rec.guardian_assessment.get("approved_for_pipeline") is False
        ):
            raise PermissionError(f"Approval {approval_id} cannot override Guardian rejection")

        inc_current = self.store.get_incident(approval_rec.incident_id)
        if inc_current and inc_current.status.value in TERMINAL_OR_HALTED_INCIDENT_STATUSES:
            execution_fence.mark_incident_terminal(inc_current.id, inc_current.status.value)
            return state or AgentState(
                incident_id=inc_current.id,
                alert_payload={"id": inc_current.id, "ip": inc_current.target_ip, "title": inc_current.title},
                status=inc_current.status.value,
                execution_results=list(inc_current.execution_results or []),
                verification_report=inc_current.verification_report,
            )

        # Verify plan hash was NOT tampered with post-approval before resuming
        self.store.verify_approval_plan_integrity(approval_id)

        if state is None:
            inc = self.store.get_incident(approval_rec.incident_id)
            bundle = self.store.get_incident_dossier_bundle(approval_rec.incident_id) or {}
            proposals = bundle.get("proposals") or []
            latest_prop = None
            if proposals:
                import json as _json
                raw_p = proposals[0].get("proposal_json")
                latest_prop = _json.loads(raw_p) if isinstance(raw_p, str) else raw_p
            anomalies = list(inc.anomalies) if inc and inc.anomalies else [
                {"id": "ANOM-RESUMED", "metric": "correlated_threat_anomaly", "source": "SQLiteStore", "value": approval_rec.risk_score}
            ]
            meta = (
                (getattr(inc, "evidence_summary", None) or {}).get("metadata")
                or getattr(inc, "metadata", None)
                or (bundle.get("incident") or {}).get("metadata")
                or {}
            )
            state = AgentState(
                incident_id=approval_rec.incident_id,
                alert_payload={
                    "id": approval_rec.incident_id,
                    "ip": approval_rec.target_ip,
                    "title": inc.title if inc else "Resumed Incident",
                    "severity": inc.severity if inc else "HIGH",
                    "source": meta.get("source", "CyberHealStore"),
                },
                incident_type=inc.incident_type if inc else "PREDICTIVE",
                attack_stage=approval_rec.predicted_stage,
                trajectory_risk_score=float(approval_rec.risk_score or 0.0),
                confidence_score=max(0.85, float(inc.risk_score if inc else 0.85)),
                anomalies=anomalies,
                root_cause=(inc.root_causes[0] if inc and inc.root_causes else None),
                remediation_plan=list(approval_rec.proposed_actions or []),
                rollback_plan=list(approval_rec.rollback_plan or []),
                response_proposal=latest_prop,
                plan_hash=approval_rec.plan_hash,
                approval_id=approval_id,
                requires_human_approval=True,
                asset_criticality=str(meta.get("asset_criticality", "MEDIUM")),
                action_safety=str((latest_prop or {}).get("action_safety", "GUARDED")),
                trigger_decision={"decision": "HUMAN_REVIEW"},
                historical_replay_mode=bool(meta.get("historical_replay_mode", True)),
            )

        # Revalidate Guardian safety & proposal integrity right before simulation
        if state.response_proposal is None and state.remediation_plan:
            first = state.remediation_plan[0] if isinstance(state.remediation_plan[0], dict) else {}
            state.response_proposal = {
                "proposal_id": approval_rec.proposal_id or f"PROP-{state.incident_id[:8]}",
                "action_type": str(first.get("action_type") or first.get("action", "MONITOR_TELEMETRY")).upper(),
                "action_safety": state.action_safety if str(state.action_safety).upper() != "UNKNOWN" else "GUARDED",
                "target_asset": str(first.get("target") or approval_rec.target_ip),
                "proposal_hash": approval_rec.plan_hash,
                "expires_ts": approval_rec.expires_at,
                "simulation_params": {"rate_limit_pps": 1000, "hz": 100},
            }
        state.plan_hash = approval_rec.plan_hash
        state.approval_id = approval_id
        state.requires_human_approval = True
        state.guardian_approved = True

        # Re-run Guardian integrity & expiry validation check prior to execution
        try:
            state = self._run_agent_tracked(self.guardian, state, step_order=5)
        except (TimeoutError, StaleExecutionError) as t_err:
            return self._fail_closed_timeout_escalation(state, t_err)
        if not state.guardian_approved:
            state = self._run_agent_tracked(self.final_status, state, step_order=6)
            state = self._run_agent_tracked(self.scribe, state, step_order=7)
            return state

        self.log(state.incident_id, f"Resuming SAFE_MODE simulation following authorization by '{operator_id}'.")
        state.approved_by = operator_id
        state.approval_status = "APPROVED"
        _emit_ws(
            MonitoringEventType.APPROVAL_COMPLETED,
            {"incident_id": state.incident_id, "approval_id": approval_id, "operator_id": operator_id, "decision": "APPROVED"},
        )
        return await self._execute_and_verify(state)

    def _fail_closed_timeout_escalation(self, state: AgentState, t_err: Exception) -> AgentState:
        self.log(state.incident_id, f"FAIL_CLOSED | {t_err}; halting workflow and escalating to SOC operator.")
        state.guardian_approved = False
        state.escalated = True
        state.status = "ESCALATED"
        execution_fence.mark_incident_terminal(state.incident_id, "ESCALATED")
        try:
            self.store.update_incident_status(
                incident_id=state.incident_id,
                new_status=IncidentStatus.ESCALATED,
                reason=str(t_err),
                actor="CommanderTimeoutGuard",
                final_outcome=f"Agent timeout/stale fence fail-closed: {t_err}",
                enforce_fsm=False,
            )
        except Exception:
            pass
        state.agent_timeout_s = None
        state = self._run_agent_tracked(self.scribe, state, step_order=10, timeout_s=15.0, enforce_fence=False)
        return state

    async def handle_rejection(
        self,
        approval_id: str,
        operator_id: str,
        reason: str,
        state: AgentState,
    ) -> AgentState:
        self.log(state.incident_id, f"Remediation plan rejected by operator '{operator_id}': {reason}")
        state.status = "REJECTED"
        state.rejection_reason = reason
        state.approval_status = "REJECTED"

        state = self._run_agent_tracked(self.rlm, state, step_order=7)
        state.status = "REJECTED"
        state = self._run_agent_tracked(self.final_status, state, step_order=8)
        self.store.attach_details(
            incident_id=state.incident_id,
            learning_record=state.learning_record,
        )
        state = self._run_agent_tracked(self.scribe, state, step_order=9)
        _emit_ws(
            MonitoringEventType.APPROVAL_COMPLETED,
            {"incident_id": state.incident_id, "approval_id": approval_id, "operator_id": operator_id, "decision": "REJECTED"},
            severity="WARNING",
        )
        return state

    async def _execute_and_verify(self, state: AgentState) -> AgentState:
        state.current_step = "EXECUTION"
        _emit_ws(MonitoringEventType.SIMULATION_STARTED, {"incident_id": state.incident_id})
        try:
            state = self._run_agent_tracked(self.executor, state, step_order=6)
        except (TimeoutError, StaleExecutionError) as t_err:
            return self._fail_closed_timeout_escalation(state, t_err)
        except Exception as exc:
            state.execution_results.append({"simulation_status": "FAILED_SIMULATED", "error_info": str(exc)})
        self.store.attach_details(
            incident_id=state.incident_id,
            execution_results=state.execution_results,
        )
        _emit_ws(MonitoringEventType.SIMULATION_COMPLETED, {"incident_id": state.incident_id, "results": state.execution_results})
        await asyncio.sleep(0.01)

        try:
            state.current_step = "VERIFICATION"
            state = self._run_agent_tracked(self.verifier, state, step_order=7)
        except (TimeoutError, StaleExecutionError) as t_err:
            return self._fail_closed_timeout_escalation(state, t_err)
        self.store.attach_details(
            incident_id=state.incident_id,
            verification_report=state.verification_report,
        )
        _emit_ws(MonitoringEventType.VERIFICATION_COMPLETED, {"incident_id": state.incident_id, "report": state.verification_report})
        await asyncio.sleep(0.01)

        # Task 10 / 6.7.2: If verification fails on a completed action, automatically restore state (lab or virtual)
        if not state.verification_passed:
            for er in state.execution_results:
                eid = er.get("execution_id")
                sim_st = er.get("simulation_status")
                if not eid or er.get("rolled_back"):
                    continue
                if sim_st == "COMPLETED_LAB_ISOLATED":
                    try:
                        rb_res = lab_executor_adapter.rollback_lab_action(
                            execution_id=eid,
                            reason="Auto-rollback triggered after independent lab verification failure",
                            actor="IndependentVerifierAutoRollback",
                            db=self.store.db,
                        )
                        if rb_res.get("rolled_back"):
                            er["rolled_back"] = True
                            er["simulation_status"] = "ROLLED_BACK_LAB_ISOLATED"
                    except Exception as rb_exc:
                        logger.warning("Lab auto-rollback failed for %s: %s", eid, rb_exc)
                elif sim_st == "COMPLETED_SIMULATED":
                    try:
                        rb_res = safe_simulation_env.execute_simulated_rollback(
                            execution_id=eid,
                            reason="Auto-rollback triggered after post-response verification failure",
                            actor="VerifierAutoRollback",
                            db=self.store.db,
                        )
                        if rb_res.get("rolled_back"):
                            er["rolled_back"] = True
                            er["simulation_status"] = "ROLLED_BACK_SIMULATED"
                    except Exception as rb_exc:
                        logger.warning("Auto-rollback skipped/failed for %s: %s", eid, rb_exc)
            self.store.attach_details(incident_id=state.incident_id, execution_results=state.execution_results)

        try:
            state.current_step = "FINAL_STATUS"
            state = self._run_agent_tracked(self.final_status, state, step_order=8)
            await asyncio.sleep(0.01)

            state.current_step = "RLM_CAPTURE"
            state = self._run_agent_tracked(self.rlm, state, step_order=9)
            self.store.attach_details(
                incident_id=state.incident_id,
                learning_record=state.learning_record,
            )

            state.current_step = "SCRIBE"
            state = self._run_agent_tracked(self.scribe, state, step_order=10)
        except (TimeoutError, StaleExecutionError) as t_err:
            return self._fail_closed_timeout_escalation(state, t_err)
        state.current_step = "COMPLETED"
        execution_fence.mark_incident_terminal(state.incident_id, state.status)
        _emit_ws(MonitoringEventType.INCIDENT_STATUS_CHANGED, {"incident_id": state.incident_id, "status": state.status})
        return state

    def rollback_execution(
        self,
        incident_id: str,
        execution_id: str,
        reason: str = "Operator requested simulated rollback",
        actor: str = "SOC_Operator",
        simulate_failure: bool = False,
    ) -> dict[str, Any]:
        """Perform simulated or isolated-lab rollback cleanly without OS firewall mutations."""
        if str(execution_id).startswith("LABEXEC-"):
            res = lab_executor_adapter.rollback_lab_action(
                execution_id=execution_id,
                reason=reason,
                actor=actor,
                db=self.store.db,
            )
            if res.get("rolled_back"):
                try:
                    self.store.update_incident_status(
                        incident_id=incident_id,
                        new_status=IncidentStatus.ROLLED_BACK_SIMULATED,
                        reason=reason,
                        actor=actor,
                        final_outcome=f"[ISOLATED_LAB] Rollback completed ({execution_id}): {reason}",
                        enforce_fsm=False,
                    )
                except Exception:
                    pass
                _emit_ws(MonitoringEventType.ROLLBACK_COMPLETED, res)
            return res

        res = safe_simulation_env.execute_simulated_rollback(
            execution_id=execution_id,
            reason=reason,
            actor=actor,
            db=self.store.db,
            simulate_failure=simulate_failure,
        )
        if res.get("rolled_back"):
            try:
                self.store.update_incident_status(
                    incident_id=incident_id,
                    new_status=IncidentStatus.ROLLED_BACK_SIMULATED,
                    reason=reason,
                    actor=actor,
                    final_outcome=f"Simulated rollback completed ({execution_id}): {reason}",
                    enforce_fsm=False,
                )
            except Exception:
                pass
            _emit_ws(MonitoringEventType.ROLLBACK_COMPLETED, res)
        else:
            try:
                self.store.update_incident_status(
                    incident_id=incident_id,
                    new_status=IncidentStatus.ESCALATED,
                    reason=f"Simulated rollback failed ({execution_id}): {reason}",
                    actor=actor,
                    final_outcome=f"Simulated rollback failed: {res.get('error', reason)}",
                    enforce_fsm=False,
                )
            except Exception:
                pass
            _emit_ws(MonitoringEventType.ROLLBACK_COMPLETED, res)
        return res


# Global orchestrator singleton
commander_agent = CommanderAgent()
