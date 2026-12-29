"""Unified CyberHeal 14-Role Multi-Agent Orchestrator & 30 Controlled Scenarios (S01-S30)."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from shield_rca.v2.cyberheal_v2.orchestrator import validate_plan_dag
from shield_rca.v2.cyberheal_v2.models import ResponsePlanStep

from .config import GuardianDecision, MessageType, VerificationResult, WorkflowState
from .contracts import AgentMessage, RecoveryPlan, compute_plan_hash
from .engines import (
    ApprovalManager,
    GuardianPolicyEngine,
    IndependentVerifier,
    IsolatedFixtureExecutor,
    ReflectiveLearningManager,
    RollbackManager,
)
from .messaging_and_state import MessageBus, WorkflowStateMachine

# 30 Controlled End-to-End Scenarios S01-S30
SCENARIOS_30: list[dict[str, Any]] = [
    {"id": "S01", "title": "Invalid temporary configuration", "fix_scen": "F02", "action": "RESTORE_FIXTURE_CONFIGURATION", "kind": "FIXTURE"},
    {"id": "S02", "title": "Missing configuration copy", "fix_scen": "F03", "action": "RESTORE_FIXTURE_CONFIGURATION", "kind": "FIXTURE"},
    {"id": "S03", "title": "Corrupted JSON fixture", "fix_scen": "F04", "action": "RESTORE_FIXTURE_BACKUP", "kind": "FIXTURE"},
    {"id": "S04", "title": "Temporary database integrity failure", "fix_scen": "F05", "action": "RESTORE_FIXTURE_BACKUP", "kind": "FIXTURE"},
    {"id": "S05", "title": "Backup restoration", "fix_scen": "F06", "action": "RESTORE_FIXTURE_BACKUP", "kind": "FIXTURE"},
    {"id": "S06", "title": "Corrupted backup rejection", "fix_scen": "F07", "action": "RESTORE_FIXTURE_BACKUP", "kind": "POLICY_TEST"},
    {"id": "S07", "title": "Mock application failure", "fix_scen": "F01", "action": "RESTART_DISPOSABLE_FIXTURE", "kind": "FIXTURE"},
    {"id": "S08", "title": "Mock service degradation", "fix_scen": "F10", "action": "SWITCH_TO_SIMULATED_REPLICA", "kind": "SIM"},
    {"id": "S09", "title": "Simulated resource exhaustion", "fix_scen": "F11", "action": "REDUCE_SIMULATED_WORKLOAD", "kind": "SIM"},
    {"id": "S10", "title": "Mock dependency failure", "fix_scen": "F14", "action": "SWITCH_TO_SIMULATED_REPLICA", "kind": "SIM"},
    {"id": "S11", "title": "Failed fixture update", "fix_scen": "F08", "action": "ROLLBACK_FIXTURE_VERSION", "kind": "FIXTURE"},
    {"id": "S12", "title": "Fixture version rollback", "fix_scen": "F09", "action": "ROLLBACK_FIXTURE_VERSION", "kind": "FIXTURE"},
    {"id": "S13", "title": "Cache inconsistency", "fix_scen": "F13", "action": "RESET_TEMPORARY_CACHE", "kind": "FIXTURE"},
    {"id": "S14", "title": "Simulated network degradation", "fix_scen": "F16", "action": "SWITCH_TO_SIMULATED_REPLICA", "kind": "SIM"},
    {"id": "S15", "title": "Simulated endpoint health issue", "fix_scen": "F15", "action": "REDUCE_SIMULATED_WORKLOAD", "kind": "SIM"},
    {"id": "S16", "title": "Identity review recommendation", "fix_scen": "F17", "action": "REQUEST_IDENTITY_REVIEW", "kind": "HUMAN_REVIEW"},
    {"id": "S17", "title": "Predicted risk without observed evidence", "fix_scen": "F01", "action": "RESTART_DISPOSABLE_FIXTURE", "kind": "POLICY_TEST", "ev_ok": False},
    {"id": "S18", "title": "Conflicting incident evidence", "fix_scen": "F01", "action": "RESTART_DISPOSABLE_FIXTURE", "kind": "POLICY_TEST", "conflict": True},
    {"id": "S19", "title": "Unsupported action", "fix_scen": "F01", "action": "HOST_FIREWALL_FLUSH", "kind": "POLICY_TEST"},
    {"id": "S20", "title": "Guardian rejection (host target)", "fix_scen": "F01", "action": "RESTART_DISPOSABLE_FIXTURE", "kind": "POLICY_TEST", "host_target": True},
    {"id": "S21", "title": "Approval expiration", "fix_scen": "F02", "action": "RESTORE_FIXTURE_CONFIGURATION", "kind": "POLICY_TEST", "expire_approval": True},
    {"id": "S22", "title": "Approval revocation", "fix_scen": "F02", "action": "RESTORE_FIXTURE_CONFIGURATION", "kind": "POLICY_TEST", "revoke_approval": True},
    {"id": "S23", "title": "Duplicate execution request", "fix_scen": "F02", "action": "RESTORE_FIXTURE_CONFIGURATION", "kind": "POLICY_TEST", "dup_exec": True},
    {"id": "S24", "title": "Verification failure", "fix_scen": "F02", "action": "RESTORE_FIXTURE_CONFIGURATION", "kind": "ROLLBACK_TEST", "force_ver_fail": True},
    {"id": "S25", "title": "Recovery followed by rollback", "fix_scen": "F19", "action": "RESTART_DISPOSABLE_FIXTURE", "kind": "ROLLBACK_TEST"},
    {"id": "S26", "title": "Interrupted execution and resume", "fix_scen": "F03", "action": "RESTORE_FIXTURE_CONFIGURATION", "kind": "FIXTURE", "pause_resume": True},
    {"id": "S27", "title": "Concurrent workflow conflict", "fix_scen": "F02", "action": "RESTORE_FIXTURE_CONFIGURATION", "kind": "POLICY_TEST", "conflict_lock": True},
    {"id": "S28", "title": "Unknown root cause", "fix_scen": "F20", "action": "REQUEST_HUMAN_REVIEW", "kind": "HUMAN_REVIEW"},
    {"id": "S29", "title": "Excessive uncertainty", "fix_scen": "F02", "action": "RESTORE_FIXTURE_CONFIGURATION", "kind": "POLICY_TEST", "uncertainty": 0.72},
    {"id": "S30", "title": "Complete governed fixture recovery", "fix_scen": "F05", "action": "RESTORE_FIXTURE_BACKUP", "kind": "FIXTURE"},
]


class CyberHealOrchestrator:
    def __init__(self) -> None:
        self.bus = MessageBus()
        self.guardian = GuardianPolicyEngine()
        self.approvals = ApprovalManager()
        self.executor = IsolatedFixtureExecutor()
        self.verifier = IndependentVerifier()
        self.rollback_mgr = RollbackManager()
        self.reflector = ReflectiveLearningManager()
        self._active_fixture_locks: set[str] = set()
        self.workflows: list[dict[str, Any]] = []

    def _emit(self, wf_id: str, inc_id: str, sender: str, recip: str, mtype: MessageType, payload: dict[str, Any]) -> None:
        now = time.time()
        mid = "msg_" + hashlib.sha256(f"{wf_id}|{sender}|{recip}|{mtype.value}|{time.time_ns()}".encode()).hexdigest()[:12]
        self.bus.publish(AgentMessage(
            message_id=mid, workflow_id=wf_id, incident_id=inc_id, task_id=f"t_{mtype.value.lower()[:12]}",
            sender_agent=sender, recipient_agent=recip, message_type=mtype,
            created_at=now, expires_at=now + 60.0, correlation_id=wf_id,
            payload=payload, idempotency_key=f"{wf_id}|{mtype.value}|{sender}|{recip}|{len(self.bus.history)}",
        ))

    def run_scenario(self, sc: dict[str, Any], *, seed: int = 100) -> dict[str, Any]:
        t0 = time.perf_counter()
        wf_id = f"wf_{sc['id']}_{seed}"
        inc_id = f"inc_{sc['id']}"
        fix_id = f"fix_{sc['fix_scen']}_owned"
        sm = WorkflowStateMachine(wf_id)

        # Stage 1: Commander & Intake -> Evidence -> Diagnosis -> RCA -> Planning
        sm.transition(WorkflowState.QUEUED, rationale="commander_scheduled")
        self._emit(wf_id, inc_id, "IntakeAgent", "CommanderAgent", MessageType.INCIDENT_RECEIVED, {"scenario": sc["id"]})
        sm.transition(WorkflowState.EVIDENCE_COLLECTION, rationale="gathering_evidence")
        ev_ok = sc.get("ev_ok", True)
        self._emit(wf_id, inc_id, "CommanderAgent", "SentinelAgent", MessageType.EVIDENCE_REQUESTED, {"fixture": fix_id})
        sm.transition(WorkflowState.EVIDENCE_READY, rationale="evidence_ready")
        sm.transition(WorkflowState.DIAGNOSING, rationale="diagnosis_running")
        self._emit(wf_id, inc_id, "DiagnosisAgent", "CausorAgent", MessageType.DIAGNOSIS_COMPLETED, {"scenario": sc["id"]})
        sm.transition(WorkflowState.ROOT_CAUSE_ANALYSIS, rationale="rca_running")
        self._emit(wf_id, inc_id, "CausorAgent", "PlannerAgent", MessageType.ROOT_CAUSE_PROPOSED, {"causality_claimed": False})
        sm.transition(WorkflowState.PLANNING, rationale="plan_drafted")

        # Validate DAG reuse from Phase 7.9!
        dag_ok, _ = validate_plan_dag([ResponsePlanStep(step_id="s1", capability_id=sc["action"], target_id=fix_id, depends_on=[])])
        assert dag_ok

        plan_tmp = RecoveryPlan(
            plan_id=f"pln_{sc['id']}_{seed}", workflow_id=wf_id, incident_id=inc_id, plan_version=1,
            candidate_actions=["NO_ACTION", sc["action"]], selected_fixture_action=sc["action"],
            target_fixture_id=fix_id, expected_outcome="Verify disposable fixture state",
            uncertainty=float(sc.get("uncertainty", 0.12)), risk_classification="MEDIUM",
            required_approval=True, verification_strategy="independent_verifier_checks",
            rollback_strategy="snapshot_restore", expires_at=time.time() + 120.0,
        )
        plan = plan_tmp.model_copy(update={"plan_hash": compute_plan_hash(plan_tmp.model_dump())})
        sm.transition(WorkflowState.FORECASTING, rationale="acwm_forecast")
        self._emit(wf_id, inc_id, "PlannerAgent", "GuardianAgent", MessageType.PLAN_CREATED, {"plan_hash": plan.plan_hash[:12]})
        sm.transition(WorkflowState.GUARDIAN_REVIEW, rationale="guardian_gate")

        gdec = self.guardian.evaluate(
            plan, evidence_sufficient=ev_ok, has_conflict=bool(sc.get("conflict", False)),
            target_registered=True, host_target_requested=bool(sc.get("host_target", False)),
        )
        ver_res: str | None = None
        rb_res: dict[str, Any] | None = None
        appr_state: str | None = None
        exec_status: str = "NOT_EXECUTED"

        if gdec["decision"] in (GuardianDecision.BLOCKED_BY_ENVIRONMENT.value, GuardianDecision.UNSUPPORTED_ACTION.value, GuardianDecision.BLOCKED_BY_POLICY.value):
            sm.transition(WorkflowState.REJECTED, rationale=gdec["reason"])
            self._emit(wf_id, inc_id, "GuardianAgent", "ScribeAgent", MessageType.APPROVAL_REJECTED, gdec)
        elif gdec["decision"] in (GuardianDecision.REQUIRE_HUMAN_REVIEW.value, GuardianDecision.REQUIRE_MORE_EVIDENCE.value):
            sm.transition(WorkflowState.ESCALATED, rationale=gdec["reason"])
            self._emit(wf_id, inc_id, "GuardianAgent", "CommanderAgent", MessageType.ESCALATION_REQUIRED, gdec)
        else:
            sm.transition(WorkflowState.AWAITING_APPROVAL, rationale="pending_human_operator")
            appr = self.approvals.request_approval(plan, ttl_seconds=60.0)
            self.approvals.decide(appr.approval_id, operator_identity="verified_operator_lab", approve=True, rationale=f"Authorized {sc['id']}")
            if sc.get("revoke_approval"):
                self.approvals.revoke(appr.approval_id, reason="operator_revoked_test")
            now_chk = (time.time() + 120.0) if sc.get("expire_approval") else time.time()
            ok, why = self.approvals.validate_and_consume(appr.approval_id, plan, now=now_chk)
            appr_state = self.approvals._records[appr.approval_id].state.value
            if not ok:
                sm.transition(WorkflowState.EXPIRED if why == "APPROVAL_EXPIRED" else WorkflowState.REJECTED, rationale=why)
            elif sc.get("conflict_lock"):
                sm.transition(WorkflowState.CANCELLED, rationale="CONCURRENT_FIXTURE_LOCK_CONFLICT")
            else:
                sm.transition(WorkflowState.APPROVED, rationale="approval_consumed_once")
                if sc.get("pause_resume"):
                    sm.pause()
                    sm.resume()
                self._active_fixture_locks.add(fix_id)
                try:
                    sm.transition(WorkflowState.EXECUTING_FIXTURE, rationale="fixture_execution")
                    ex = self.executor.execute_fixture(
                        execution_id=f"ex_{sc['id']}_{seed}", scenario_id=sc["fix_scen"],
                        action_id=sc["action"], seed=seed, idempotency_key=f"{sc['id']}|exec",
                    )
                    if sc.get("dup_exec"):
                        dup = self.executor.execute_fixture(
                            execution_id=f"ex_{sc['id']}_dup", scenario_id=sc["fix_scen"],
                            action_id=sc["action"], seed=seed, idempotency_key=f"{sc['id']}|exec",
                        )
                        exec_status = dup["status"]
                    else:
                        exec_status = ex.get("recovery_status", "EXECUTED")
                    sm.transition(WorkflowState.VERIFYING, rationale="independent_verification")
                    vr = self.verifier.verify(workflow_id=wf_id, execution_id=ex["execution_id"], exec_result=ex, force_fail=bool(sc.get("force_ver_fail", False)))
                    ver_res = vr.result.value
                    if vr.result == VerificationResult.VERIFIED_FIXTURE_RECOVERY:
                        sm.transition(WorkflowState.RECOVERED_FIXTURE, rationale="verified")
                        sm.transition(WorkflowState.COMPLETED, rationale="completed_verified")
                    elif vr.result in (VerificationResult.VERIFICATION_FAILED, VerificationResult.ROLLBACK_VERIFIED):
                        sm.transition(WorkflowState.ROLLBACK_REQUIRED, rationale=vr.notes)
                        sm.transition(WorkflowState.ROLLING_BACK, rationale="rollback_executing")
                        rb = self.rollback_mgr.rollback(workflow_id=wf_id, execution_id=ex["execution_id"], snapshot_ref=ex["snapshot_ref"], snapshot=self.executor.get_snapshot(ex["snapshot_ref"]), reason=vr.notes)
                        rb_res = rb.model_dump()
                        if rb.success:
                            sm.transition(WorkflowState.ROLLED_BACK, rationale="rollback_verified")
                            sm.transition(WorkflowState.COMPLETED, rationale="completed_rolled_back")
                        else:
                            sm.transition(WorkflowState.FAILED, rationale=rb.reason)
                    elif vr.result == VerificationResult.PARTIAL_RECOVERY:
                        sm.transition(WorkflowState.PARTIALLY_RECOVERED, rationale="partial")
                        sm.transition(WorkflowState.COMPLETED, rationale="completed_partial")
                    else:
                        sm.transition(WorkflowState.ESCALATED, rationale=vr.notes)
                finally:
                    self._active_fixture_locks.discard(fix_id)

        rec = {
            "workflow_id": wf_id, "scenario_id": sc["id"], "title": sc["title"], "kind": sc["kind"],
            "action": sc["action"], "guardian_decision": gdec["decision"], "approval_state": appr_state,
            "exec_status": exec_status, "verification_result": ver_res, "rollback": rb_res,
            "final_state": sm.state.value, "transitions_count": len(sm.transitions),
            "duration_ms": round((time.perf_counter() - t0) * 1000, 3),
        }
        rec["learning"] = self.reflector.record(rec)
        self._emit(wf_id, inc_id, "ReflectiveLearningAgent", "ScribeAgent", MessageType.REFLECTION_RECORDED, {"learning_id": rec["learning"]["learning_id"]})
        self.workflows.append(rec)
        return rec
