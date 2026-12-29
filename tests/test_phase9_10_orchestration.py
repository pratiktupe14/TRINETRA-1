"""Focused unit, governance, approval, rollback, isolation, DB & API tests for Phase 9.10."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shield_rca.v3.cyberheal_orchestration.agent_registry import get_canonical_agent_inventory, register_agent_guard
from shield_rca.v3.cyberheal_orchestration.config import MessageType, VerificationResult, WorkflowState
from shield_rca.v3.cyberheal_orchestration.contracts import AgentMessage, RecoveryPlan, compute_plan_hash
from shield_rca.v3.cyberheal_orchestration.engines import ApprovalManager, GuardianPolicyEngine, RollbackManager
from shield_rca.v3.cyberheal_orchestration.messaging_and_state import MessageBus, WorkflowStateMachine
from shield_rca.v3.cyberheal_orchestration.orchestrator import CyberHealOrchestrator, SCENARIOS_30
from shield_rca.v3.cyberheal_orchestration.storage import OrchestrationRepository


def test_canonical_14_agents_and_no_duplicates():
    inv = get_canonical_agent_inventory()
    assert len(inv) == 14
    with pytest.raises(ValueError, match="DUPLICATE_AGENT_FORBIDDEN"):
        register_agent_guard("GuardianAgent")
    with pytest.raises(ValueError, match="UNREGISTERED_AGENT_FORBIDDEN"):
        register_agent_guard("ShadowRogueAgent")


def test_message_bus_ttl_dedup_and_self_loop_guard():
    bus = MessageBus(max_hops=5)
    now = time.time()
    m = AgentMessage(
        message_id="m1", workflow_id="w1", incident_id="i1", task_id="t1",
        sender_agent="IntakeAgent", recipient_agent="SentinelAgent",
        message_type=MessageType.INCIDENT_RECEIVED, created_at=now, expires_at=now + 60,
        correlation_id="w1", idempotency_key="k1",
    )
    assert bus.publish(m, now=now) == (True, "ENQUEUED")
    assert bus.publish(m, now=now) == (False, "DUPLICATE_SKIPPED")

    # Expired rejected
    m_exp = m.model_copy(update={"message_id": "m2", "idempotency_key": "k2", "expires_at": now - 1})
    assert bus.publish(m_exp, now=now) == (False, "EXPIRED")

    # Self-loop rejected
    m_loop = m.model_copy(update={"message_id": "m3", "idempotency_key": "k3", "recipient_agent": "IntakeAgent"})
    assert bus.publish(m_loop, now=now) == (False, "SELF_LOOP_REJECTED")


def test_workflow_state_machine_transitions_pause_resume_and_occ():
    sm = WorkflowStateMachine("w_sm")
    v2 = sm.transition(WorkflowState.QUEUED, expected_version=1, rationale="queued")
    assert v2 == 2
    with pytest.raises(RuntimeError, match="CONCURRENCY_CONFLICT"):
        sm.transition(WorkflowState.EVIDENCE_COLLECTION, expected_version=1)
    with pytest.raises(ValueError, match="INVALID_TRANSITION"):
        sm.transition(WorkflowState.EXECUTING_FIXTURE)
    sm.pause()
    with pytest.raises(ValueError, match="WORKFLOW_PAUSED"):
        sm.transition(WorkflowState.EVIDENCE_COLLECTION)
    sm.resume()
    assert sm.transition(WorkflowState.EVIDENCE_COLLECTION) == 3


def test_approval_binding_anti_self_approve_plan_tamper_and_rollback():
    plan_tmp = RecoveryPlan(
        plan_id="p1", workflow_id="w1", incident_id="i1", plan_version=1,
        candidate_actions=["NO_ACTION", "RESTORE_FIXTURE_BACKUP"],
        selected_fixture_action="RESTORE_FIXTURE_BACKUP", target_fixture_id="fix_F05",
        expected_outcome="restore", verification_strategy="sha256",
        rollback_strategy="snap", expires_at=time.time() + 120,
    )
    plan = plan_tmp.model_copy(update={"plan_hash": compute_plan_hash(plan_tmp.model_dump())})

    g = GuardianPolicyEngine()
    assert g.evaluate(plan, host_target_requested=True)["decision"] == "BLOCKED_BY_ENVIRONMENT"
    assert g.evaluate(plan, evidence_sufficient=False)["decision"] == "REQUIRE_MORE_EVIDENCE"
    assert g.evaluate(plan)["decision"] == "REQUIRE_APPROVAL"

    am = ApprovalManager()
    ap = am.request_approval(plan, ttl_seconds=60)
    with pytest.raises(PermissionError, match="AGENT_SELF_APPROVAL_FORBIDDEN"):
        am.decide(ap.approval_id, operator_identity="PlannerAgent", approve=True)
    with pytest.raises(PermissionError, match="FORGED_OR_UNAUTHENTICATED_OPERATOR"):
        am.decide(ap.approval_id, operator_identity="FORGED", approve=True)

    am.decide(ap.approval_id, operator_identity="op_verified", approve=True)
    # Tampering invalidates approval!
    tampered = plan.model_copy(update={"plan_version": 2})
    assert am.validate_and_consume(ap.approval_id, tampered) == (False, "PLAN_MODIFIED_APPROVAL_INVALIDATED")
    # Valid one-time consume succeeds, replay fails!
    assert am.validate_and_consume(ap.approval_id, plan) == (True, "CONSUMED_OK")
    assert am.validate_and_consume(ap.approval_id, plan) == (False, "APPROVAL_ALREADY_CONSUMED")

    rbm = RollbackManager()
    assert rbm.rollback(workflow_id="w1", execution_id="e1", snapshot_ref="s1", snapshot=None, reason="missing").success is False


def test_orchestrator_30_scenarios_and_storage(tmp_path: Path):
    assert len(SCENARIOS_30) == 30
    orch = CyberHealOrchestrator()
    res = [orch.run_scenario(sc, seed=500 + i) for i, sc in enumerate(SCENARIOS_30)]
    by_id = {r["scenario_id"]: r for r in res}
    assert by_id["S19"]["final_state"] == "REJECTED"
    assert by_id["S20"]["final_state"] == "REJECTED"
    assert by_id["S21"]["final_state"] == "EXPIRED"
    assert by_id["S22"]["final_state"] == "REJECTED"
    assert by_id["S23"]["exec_status"] == "DUPLICATE_SKIPPED"
    assert by_id["S24"]["final_state"] == "COMPLETED" and by_id["S24"]["rollback"]["success"] is True
    assert by_id["S25"]["rollback"]["success"] is True
    assert by_id["S26"]["final_state"] == "COMPLETED"
    assert by_id["S27"]["final_state"] == "CANCELLED"
    assert by_id["S30"]["verification_result"] == VerificationResult.VERIFIED_FIXTURE_RECOVERY.value

    repo = OrchestrationRepository(db_path=tmp_path / "cho_test.sqlite")
    repo.save_agents(get_canonical_agent_inventory())
    repo.save_workflows(res)
    repo.save_messages(orch.bus.history)
    assert repo.integrity_check() == "ok"
    assert repo.get_counts()["cho_workflows"] == 30


def test_cho_api_auth_export_and_host_blocked(tmp_path: Path, monkeypatch):
    man_dir = tmp_path / "manifests"
    man_dir.mkdir(parents=True)
    (man_dir / "phase9_10_results.json").write_text(json.dumps({
        "phase": "9.10", "status": "COMPLETED_WITH_SCIENTIFIC_LIMITATIONS",
        "metrics": {"total_scenarios": 1}, "db_integrity": "ok", "db_counts": {},
        "scenarios": [{"workflow_id": "wf_S30", "scenario_id": "S30", "kind": "FIXTURE", "final_state": "COMPLETED", "learning": {"learning_id": "l1"}}],
        "messages_sample": [], "experiments_a_to_z": [{"id": "A", "name": "Agents", "status": "PASS", "evidence": "14"}],
    }), encoding="utf-8")
    monkeypatch.setenv("TRINETRA_CHO_V3_ROOT", str(tmp_path))
    monkeypatch.setenv("TRINETRA_CHO_EXPORT_DIR", str(tmp_path / "exports"))
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "cho-test-token-1234567890")

    from configs.api.v3_cyberheal_orchestration_routes import v3_cho_router
    app = FastAPI()
    app.include_router(v3_cho_router)
    client = TestClient(app)

    assert client.get("/api/v3/cyberheal-orchestration/overview").status_code == 200
    assert len(client.get("/api/v3/cyberheal-orchestration/agents").json()["items"]) == 14
    assert client.get("/api/v3/cyberheal-orchestration/workflows").status_code == 200
    assert client.get("/api/v3/cyberheal-orchestration/messages").status_code == 200
    assert client.get("/api/v3/cyberheal-orchestration/learning").status_code == 200
    assert client.get("/api/v3/cyberheal-orchestration/experiments").status_code == 200

    assert client.get("/api/v3/cyberheal-orchestration/export/csv").status_code == 401
    hdr = {"X-TRINETRA-Token": "cho-test-token-1234567890"}
    assert client.get("/api/v3/cyberheal-orchestration/export/exe", headers=hdr).status_code == 400
    assert client.get("/api/v3/cyberheal-orchestration/export/csv", headers=hdr).status_code == 200
    assert client.post("/api/v3/cyberheal-orchestration/execute-host").status_code == 401
    assert client.post("/api/v3/cyberheal-orchestration/execute-host", headers=hdr).status_code == 403
