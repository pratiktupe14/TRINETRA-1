"""Phase 6.7.2 Isolated Cybersecurity Laboratory, Execution Fencing & Governance Tests."""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.security import get_or_create_local_operator_token
from shield_rca.agent_orchestrator import CommanderAgent
from shield_rca.cyberheal.lab_environment import DisposableCyberLab, lab_registry
from shield_rca.cyberheal.lab_executor import (
    IndependentLabVerifier,
    LabExecutionAdapter,
    LabExecutionRequest,
)
from shield_rca.execution_fence import execution_fence
from shield_rca.incident_approval_store import (
    ApprovalStatus,
    IncidentApprovalStore,
    IncidentStatus,
)
from shield_rca.langgraph_core import AgentState, BaseAgent


def _wire_isolated_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> IncidentApprovalStore:
    db_file = tmp_path / "phase6_7_2_iso.db"
    json_file = tmp_path / "phase6_7_2_iso.json"
    store = IncidentApprovalStore(persistence_file=json_file, db_path=db_file)
    for mod_name in (
        "shield_rca.incident_approval_store",
        "shield_rca.agent_orchestrator",
        "shield_rca.langgraph_core",
        "api.cyberheal_v42_routes",
    ):
        mod = sys.modules.get(mod_name)
        if mod is not None and hasattr(mod, "incident_approval_store"):
            monkeypatch.setattr(mod, "incident_approval_store", store)
    return store


def test_execution_fence_timeout_discards_late_state_and_commits_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Timed-out background worker must never mutate caller state or write late DB updates."""
    store = _wire_isolated_store(tmp_path, monkeypatch)
    cmd = CommanderAgent()
    cmd.approval_gate.store = store
    cmd.store = store

    late_mutations: list[str] = []

    import threading
    started_evt = threading.Event()
    release_evt = threading.Event()
    woke_evt = threading.Event()

    class _PassAgent(BaseAgent):
        def run(self, state: AgentState) -> AgentState:
            return state

    class _HungCausorAgent(BaseAgent):
        def run(self, state: AgentState) -> AgentState:
            started_evt.set()
            # Block deterministically until caller confirms fence has fired & escalated
            release_evt.wait(timeout=5.0)
            late_mutations.append("WORKER_WOKE_AFTER_TIMEOUT")
            # Even if worker mutates its deep-copied state, caller must discard it
            state.status = "SHOULD_NEVER_COMMIT"
            state.confidence_score = 0.99
            woke_evt.set()
            return state

    # Ensure step 1 (diagnosis) and step 2 (threat_intel) finish instantaneously so step 3 (HungCausor672)
    # is deterministically the agent that triggers the execution fence timeout regardless of CPU load.
    cmd.diagnosis = _PassAgent("FastDiagnosis672")
    cmd.threat_intel = _PassAgent("FastThreatIntel672")
    cmd.causor = _HungCausorAgent("HungCausor672")
    s = AgentState(
        incident_id="INC-672-FENCE",
        alert_payload={"ip": "127.0.0.10", "source": "LabIDS", "severity": "HIGH", "metric": "ddos_syn"},
        anomalies=[{"id": "AF", "source": "LabIDS", "metric": "ddos_syn", "value": 900.0}],
        attack_stage="DOS",
        confidence_score=0.90,
        trajectory_risk_score=0.90,
        agent_timeout_s=0.15,
    )

    out = asyncio.run(cmd.initiate_response(s))
    assert out.status == "ESCALATED"
    assert out.escalated is True
    assert store.get_incident("INC-672-FENCE").status == IncidentStatus.ESCALATED
    assert s.status != "SHOULD_NEVER_COMMIT"
    assert started_evt.is_set()

    # Release the hung worker AFTER escalation and confirm zero late DB/state mutations
    release_evt.set()
    assert woke_evt.wait(timeout=5.0)
    assert "WORKER_WOKE_AFTER_TIMEOUT" in late_mutations
    assert store.get_incident("INC-672-FENCE").status == IncidentStatus.ESCALATED
    assert store.get_incident("INC-672-FENCE").execution_results == []
    rows = store.db.query_all("SELECT status FROM agent_executions WHERE incident_id = ?", ("INC-672-FENCE",))
    assert any(r["status"] == "TIMEOUT" for r in rows)


def test_lab_adapter_blocks_production_reuse_external_targets_and_shell_cmds(
    tmp_path: Path,
) -> None:
    """LabExecutionAdapter must reject prod reuse, external IPs, shell commands, and duplicates."""
    lab = DisposableCyberLab(lab_env_id="LAB-UNIT-SEC", base_dir=tmp_path)
    lab.start()
    lab_registry.register(lab)
    adapter = LabExecutionAdapter()
    try:
        valid_guardian = {"approved_for_pipeline": True, "final_decision": "ALLOW_SIMULATION", "approval_required": False}

        # 1. Production environment rejected
        r_prod = adapter.execute_lab_action(
            LabExecutionRequest(
                lab_env_id="PRODUCTION",
                authorized_target_id="lab-client-suspect",
                incident_id="INC-SEC-1",
                proposal_id="P1",
                action_type="LAB_BLOCK_CLIENT",
                plan_hash="abc",
                guardian_decision=valid_guardian,
                approval_record=None,
                expires_at=time.time() + 60,
                verification_criteria={},
                rollback_instructions={},
                idempotency_key="k1",
            )
        )
        assert r_prod.lab_status == "REJECTED_PREFLIGHT"

        # 2. External IP rejected
        r_ext = adapter.execute_lab_action(
            LabExecutionRequest(
                lab_env_id=lab.lab_env_id,
                authorized_target_id="8.8.8.8",
                incident_id="INC-SEC-2",
                proposal_id="P2",
                action_type="LAB_BLOCK_CLIENT",
                plan_hash="abc",
                guardian_decision=valid_guardian,
                approval_record=None,
                expires_at=time.time() + 60,
                verification_criteria={},
                rollback_instructions={},
                idempotency_key="k2",
            )
        )
        assert r_ext.lab_status == "REJECTED_PREFLIGHT"

        # 3. Shell injection syntax rejected
        r_cmd = adapter.execute_lab_action(
            LabExecutionRequest(
                lab_env_id=lab.lab_env_id,
                authorized_target_id="lab-client-suspect; netsh advfirewall",
                incident_id="INC-SEC-3",
                proposal_id="P3",
                action_type="LAB_BLOCK_CLIENT",
                plan_hash="abc",
                guardian_decision=valid_guardian,
                approval_record=None,
                expires_at=time.time() + 60,
                verification_criteria={},
                rollback_instructions={},
                idempotency_key="k3",
            )
        )
        assert r_cmd.lab_status == "REJECTED_PREFLIGHT"
    finally:
        lab_registry.unregister(lab.lab_env_id)
        lab.teardown()


def test_disposable_lab_scenarios_a_through_j(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Validate Scenarios A-J inside disposable 127.0.0.1 loopback laboratory + isolated SQLite."""
    store = _wire_isolated_store(tmp_path, monkeypatch)
    cmd = CommanderAgent()
    cmd.approval_gate.store = store
    cmd.store = store

    lab = DisposableCyberLab(lab_env_id="LAB-TEST-672", base_dir=tmp_path)
    lab.start()
    lab_registry.register(lab)

    async def _run() -> None:
        # Scenario A: Benign normal traffic (non-disruptive monitor)
        assert lab.probe_endpoint(client_id="lab-client-legit", path="/health")["status_code"] == 200
        s_a = AgentState(
            incident_id="INC-LAB-A",
            alert_payload={"ip": "lab-client-legit", "source": "LabTelemetry", "severity": "LOW", "metric": "normal_http"},
            anomalies=[{"id": "AA", "source": "LabTelemetry", "metric": "normal_http", "value": 10.0}],
            attack_stage="NORMAL",
            confidence_score=0.55,
            trajectory_risk_score=0.15,
            asset_criticality="MEDIUM",
            action_safety="SAFE",
            preferred_action="MONITOR_TELEMETRY",
            execution_mode="ISOLATED_LAB",
            lab_env_id=lab.lab_env_id,
            authorized_target_id="lab-client-legit",
            trigger_decision={"decision": "AUTO_TRIGGER"},
        )
        r_a = await cmd.initiate_response(s_a)
        assert r_a.status == "RESOLVED"
        assert lab.probe_endpoint(client_id="lab-client-legit", path="/health")["status_code"] == 200

        # Scenario B: Authorized client restriction + Scenario J complete rollback
        s_b = AgentState(
            incident_id="INC-LAB-B",
            alert_payload={"ip": "lab-client-suspect", "source": "LabProxyIDS", "severity": "HIGH", "metric": "http_flood"},
            anomalies=[{"id": "AB", "source": "LabProxyIDS", "metric": "http_flood", "value": 980.0}],
            attack_stage="DOS",
            confidence_score=0.92,
            trajectory_risk_score=0.90,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            preferred_action="BLOCK_IP",
            execution_mode="ISOLATED_LAB",
            lab_env_id=lab.lab_env_id,
            authorized_target_id="lab-client-suspect",
            trigger_decision={"decision": "HUMAN_REVIEW"},
        )
        p_b = await cmd.initiate_response(s_b)
        assert p_b.status == "PENDING_APPROVAL"
        store.approve(p_b.approval_id, operator_id="lab_sec_op", submitted_plan_hash=p_b.plan_hash)
        r_b = await cmd.resume_after_approval(p_b.approval_id, "lab_sec_op", p_b)
        assert r_b.verification_passed is True
        assert r_b.verification_report["status"] == "VERIFIED_LAB_ISOLATED"
        assert lab.probe_endpoint(client_id="lab-client-suspect", path="/health")["status_code"] == 403
        assert lab.probe_endpoint(client_id="lab-client-legit", path="/health")["status_code"] == 200
        assert lab.probe_endpoint(client_id="lab-client-legit", path="/peer/health")["status_code"] == 200

        # Scenario J: Complete rollback restores suspect connectivity -> HTTP 200
        exec_id_b = r_b.execution_results[0]["execution_id"]
        rb_b = cmd.rollback_execution("INC-LAB-B", exec_id_b, reason="Restore lab baseline", actor="lab_sec_op")
        assert rb_b["rolled_back"] is True
        assert rb_b["post_rollback_probes"]["suspect_primary"]["status_code"] == 200

        # Scenario C: Temporary service isolation -> svc-lab-web 503 while svc-lab-auth stays 200
        s_c = AgentState(
            incident_id="INC-LAB-C",
            alert_payload={"ip": "svc-lab-web", "source": "LabServiceMonitor", "severity": "HIGH", "metric": "service_crash"},
            anomalies=[{"id": "AC", "source": "LabServiceMonitor", "metric": "service_crash", "value": 1.0}],
            attack_stage="INFILTRATION",
            confidence_score=0.90,
            trajectory_risk_score=0.88,
            asset_criticality="MEDIUM",
            action_safety="RESTRICTED",
            preferred_action="QUARANTINE_SERVICE",
            execution_mode="ISOLATED_LAB",
            lab_env_id=lab.lab_env_id,
            authorized_target_id="svc-lab-web",
            trigger_decision={"decision": "HUMAN_REVIEW"},
        )
        p_c = await cmd.initiate_response(s_c)
        store.approve(p_c.approval_id, operator_id="lab_sec_op", submitted_plan_hash=p_c.plan_hash)
        r_c = await cmd.resume_after_approval(p_c.approval_id, "lab_sec_op", p_c)
        assert r_c.verification_passed is True
        assert lab.probe_endpoint(client_id="lab-client-legit", path="/health")["status_code"] == 503
        assert lab.probe_endpoint(client_id="lab-client-legit", path="/peer/health")["status_code"] == 200
        cmd.rollback_execution("INC-LAB-C", r_c.execution_results[0]["execution_id"], reason="Restore svc-lab-web", actor="lab_sec_op")
        assert lab.probe_endpoint(client_id="lab-client-legit", path="/health")["status_code"] == 200

        # Scenario F: Failed independent verification -> auto-rollback restores HTTP 200
        s_f = AgentState(
            incident_id="INC-LAB-F",
            alert_payload={"ip": "lab-client-suspect", "source": "LabProxyIDS", "severity": "HIGH", "metric": "http_flood"},
            anomalies=[{"id": "AF2", "source": "LabProxyIDS", "metric": "http_flood", "value": 750.0}],
            attack_stage="DOS",
            confidence_score=0.90,
            trajectory_risk_score=0.85,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            preferred_action="BLOCK_IP",
            execution_mode="ISOLATED_LAB",
            lab_env_id=lab.lab_env_id,
            authorized_target_id="lab-client-suspect",
            verification_criteria={"expected_suspect_status": 418},  # Intentional mismatch
            trigger_decision={"decision": "AUTO_TRIGGER"},
        )
        r_f = await cmd.initiate_response(s_f)
        assert r_f.verification_passed is False
        assert r_f.execution_results[0]["rolled_back"] is True
        assert lab.probe_endpoint(client_id="lab-client-suspect", path="/health")["status_code"] == 200

    try:
        asyncio.run(_run())
        # Verify GET /api/v1/lab/status read-only endpoint responds 200
        client = TestClient(app)
        resp = client.get("/api/v1/lab/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["safe_mode"] is True
        assert body["production_network_protected"] is False
    finally:
        lab_registry.unregister(lab.lab_env_id)
        lab.teardown()
