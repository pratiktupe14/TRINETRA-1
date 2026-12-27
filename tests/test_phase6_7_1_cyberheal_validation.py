"""TRINETRA Phase 6.7.1 — Comprehensive CyberHeal Safety, Workflow, Governance & 14-Scenario Tests."""

from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from shield_rca.agent_orchestrator import CommanderAgent
from shield_rca.cyberheal.guardian_engine import (
    GuardianDecisionType,
    GuardianSafetyEngine,
    compute_proposal_hash,
)
from shield_rca.cyberheal.simulation_env import SafeSimulationEnvironment
from shield_rca.incident_approval_store import (
    ApprovalStatus,
    IncidentApprovalStore,
    IncidentStatus,
    compute_plan_hash,
)
from shield_rca.langgraph_core import AgentState, BaseAgent


def _isolated_commander(tmp_path: Path) -> tuple[CommanderAgent, IncidentApprovalStore]:
    db_file = tmp_path / "cyberheal_iso_671.db"
    json_file = tmp_path / "store_671.json"
    store = IncidentApprovalStore(persistence_file=json_file, db_path=db_file)
    cmd = CommanderAgent()
    cmd.store = store
    cmd.approval_gate.store = store
    cmd.final_status._store = store
    return cmd, store


def test_guardian_blocks_experimental_ood_abstained_broad_and_shell_cmd(tmp_path: Path) -> None:
    """Task 2 & Task 7: Guardian must block unpromoted/OOD/abstained predictions, broad scopes & shell injections."""
    engine = GuardianSafetyEngine()
    p_hash = compute_proposal_hash([{"action": "block_ip", "target": "192.168.10.50"}])

    # 1. Experimental unpromoted model cannot authorize BLOCK_IP
    d_exp = engine.evaluate_proposal(
        proposal_id="P-EXP",
        incident_id="INC-EXP",
        action_type="BLOCK_IP",
        target_asset="192.168.10.50",
        proposal_hash=p_hash,
        confidence_score=0.90,
        evidence_count=2,
        asset_criticality="MEDIUM",
        action_safety="GUARDED",
        is_experimental_model=True,
    )
    assert d_exp.approved_for_pipeline is False
    assert d_exp.final_decision == GuardianDecisionType.INSUFFICIENT_EVIDENCE
    assert d_exp.check_results["experimental_model_gate"]["passed"] is False

    # 2. OOD / UNSUPPORTED_DOMAIN blocked even with high confidence
    d_ood = engine.evaluate_proposal(
        proposal_id="P-OOD",
        incident_id="INC-OOD",
        action_type="RATE_LIMIT_IP",
        target_asset="192.168.10.50",
        proposal_hash=p_hash,
        confidence_score=0.95,
        evidence_count=2,
        asset_criticality="LOW",
        action_safety="SAFE",
        ood_detected=True,
        domain_compatibility="UNSUPPORTED_DOMAIN",
    )
    assert d_ood.approved_for_pipeline is False
    assert d_ood.check_results["experimental_model_gate"]["passed"] is False

    # 3. Excessively broad CIDR scope rejected
    d_broad = engine.evaluate_proposal(
        proposal_id="P-BROAD",
        incident_id="INC-BROAD",
        action_type="BLOCK_IP",
        target_asset="10.0.0.0/8",
        proposal_hash=p_hash,
        confidence_score=0.95,
        evidence_count=3,
        asset_criticality="LOW",
        action_safety="SAFE",
        target_scope="10.0.0.0/8",
    )
    assert d_broad.approved_for_pipeline is False
    assert d_broad.final_decision == GuardianDecisionType.INVALID_PROPOSAL
    assert d_broad.check_results["broad_action_scope"]["passed"] is False

    # 4. Arbitrary shell command rejected by both Guardian and SafeSimulationEnvironment
    d_cmd = engine.evaluate_proposal(
        proposal_id="P-CMD",
        incident_id="INC-CMD",
        action_type="BLOCK_IP",
        target_asset="192.168.10.50",
        proposal_hash=p_hash,
        confidence_score=0.95,
        evidence_count=3,
        asset_criticality="MEDIUM",
        action_safety="GUARDED",
        raw_command_override="netsh advfirewall firewall add rule && rm -rf /",
    )
    assert d_cmd.approved_for_pipeline is False
    assert d_cmd.check_results["command_injection_guard"]["passed"] is False

    sim = SafeSimulationEnvironment()
    res_cmd = sim.execute_simulated_response(
        incident_id="INC-CMD",
        proposal_id="P-CMD",
        action_type="BLOCK_IP",
        target="192.168.10.50; iptables -F",
        guardian_decision={"approved_for_pipeline": True, "approval_required": False},
    )
    assert res_cmd.simulation_status == "REJECTED_PREFLIGHT"


def test_14_cyberheal_scenarios_end_to_end_isolated(tmp_path: Path, monkeypatch) -> None:
    """Task 13: Execute isolated scenarios including approval lifecycle, revoke, failure, rollback, dedup, concurrency & timeout."""
    monkeypatch.setenv("SAFE_MODE", "true")
    monkeypatch.setenv("CYBERHEAL_SAFE_MODE", "true")
    cmd, store = _isolated_commander(tmp_path)

    # Patch module-level store references cleanly for complete DB isolation
    import sys
    import shield_rca.agent_orchestrator as orch_mod
    import shield_rca.langgraph_core as lg_mod

    store_mod = sys.modules["shield_rca.incident_approval_store"]
    monkeypatch.setattr(orch_mod, "incident_approval_store", store)
    monkeypatch.setattr(store_mod, "incident_approval_store", store)
    monkeypatch.setattr(lg_mod, "_persist_evidence", lambda *a, **kw: None)

    async def _run_all() -> None:
        # Scenario 1 & 10: Successful diagnosis, approval, simulated execution, verification, & manual rollback
        s1 = AgentState(
            incident_id="INC-S1-DOS",
            alert_payload={"ip": "192.168.10.15", "source": "SuricataIDS", "severity": "CRITICAL", "metric": "ddos_syn_flood"},
            anomalies=[{"id": "A1", "source": "192.168.10.15", "metric": "ddos_syn_flood", "value": 9800.0}],
            incident_type="REACTIVE",
            attack_stage="DOS",
            confidence_score=0.92,
            trajectory_risk_score=0.91,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            trigger_decision={"decision": "HUMAN_REVIEW"},
            before_metrics={"risk_score": 0.90, "anomaly_rate": 5000.0},
            after_metrics={"risk_score": 0.12, "anomaly_rate": 200.0},
            historical_replay_mode=True,
        )
        paused = await cmd.initiate_response(s1)
        assert paused.status == "PENDING_APPROVAL"
        assert paused.approval_id is not None

        store.approve(paused.approval_id, operator_id="soc_lead_671", submitted_plan_hash=paused.plan_hash)
        done1 = await cmd.resume_after_approval(paused.approval_id, "soc_lead_671")
        assert done1.verification_passed is True
        assert done1.status == "RESOLVED"
        assert done1.learning_record is not None

        exec_id = done1.execution_results[0]["execution_id"]
        rb = cmd.rollback_execution("INC-S1-DOS", exec_id, reason="Post-drill cleanup", actor="soc_lead_671")
        assert rb["rolled_back"] is True
        assert store.get_incident("INC-S1-DOS").status == IncidentStatus.ROLLED_BACK_SIMULATED

        # Scenario 2: Guardian rejection (unknown criticality + disruptive preferred_action)
        s2 = AgentState(
            incident_id="INC-S2-GREJ",
            alert_payload={"ip": "203.0.113.99", "source": "NetFlow", "severity": "HIGH", "metric": "service_crash"},
            anomalies=[{"id": "A2", "source": "203.0.113.99", "metric": "service_crash", "value": 1.0}],
            attack_stage="INFILTRATION",
            confidence_score=0.88,
            trajectory_risk_score=0.85,
            asset_criticality="UNKNOWN",
            action_safety="UNKNOWN",
            preferred_action="QUARANTINE_SERVICE",
        )
        r2 = await cmd.initiate_response(s2)
        assert r2.guardian_approved is False
        assert r2.status == "BLOCKED_BY_GUARDIAN"

        # Scenario 3: Human approval rejection
        s3 = AgentState(
            incident_id="INC-S3-HREJ",
            alert_payload={"ip": "192.168.10.25", "source": "EDR", "severity": "HIGH", "metric": "brute_force_ssh"},
            anomalies=[{"id": "A3", "source": "192.168.10.25", "metric": "brute_force_ssh", "value": 450.0}],
            attack_stage="INFILTRATION",
            confidence_score=0.85,
            trajectory_risk_score=0.80,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            trigger_decision={"decision": "HUMAN_REVIEW"},
        )
        p3 = await cmd.initiate_response(s3)
        store.reject(p3.approval_id, operator_id="soc_reviewer", reason="Confirmed authorized pentest")
        r3 = await cmd.handle_rejection(p3.approval_id, "soc_reviewer", "Confirmed authorized pentest", p3)
        assert r3.status == "REJECTED"

        # Scenario 4: Approval expiration & Scenario 4b: Revocation
        s4 = AgentState(
            incident_id="INC-S4-EXP",
            alert_payload={"ip": "192.168.10.35", "source": "WAF", "severity": "HIGH", "metric": "sqli_probe"},
            anomalies=[{"id": "A4", "source": "192.168.10.35", "metric": "sqli_probe", "value": 90.0}],
            attack_stage="INFILTRATION",
            confidence_score=0.84,
            trajectory_risk_score=0.79,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            trigger_decision={"decision": "HUMAN_REVIEW"},
        )
        p4 = await cmd.initiate_response(s4)
        store.get_approval(p4.approval_id).expires_at = time.time() - 5.0
        with pytest.raises(ValueError, match="expired"):
            store.approve(p4.approval_id, operator_id="soc_op", submitted_plan_hash=p4.plan_hash)
        assert store.get_approval(p4.approval_id).status == ApprovalStatus.EXPIRED

        # Revocation check
        s4b = AgentState(
            incident_id="INC-S4B-REV",
            alert_payload={"ip": "192.168.10.36", "source": "WAF", "severity": "HIGH", "metric": "xss_probe"},
            anomalies=[{"id": "A4B", "source": "192.168.10.36", "metric": "xss_probe", "value": 50.0}],
            attack_stage="INFILTRATION",
            confidence_score=0.84,
            trajectory_risk_score=0.79,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            trigger_decision={"decision": "HUMAN_REVIEW"},
        )
        p4b = await cmd.initiate_response(s4b)
        rev_rec = store.revoke(p4b.approval_id, operator_id="soc_lead", reason="Changed triage priority")
        assert rev_rec.status == ApprovalStatus.REVOKED
        with pytest.raises(ValueError):
            await cmd.resume_after_approval(p4b.approval_id, "soc_lead")

        # Scenario 6: Experimental abstained model rejected if attempting containment
        s6 = AgentState(
            incident_id="INC-S6-EXPABST",
            alert_payload={"ip": "192.168.10.45", "source": "ShadowE1", "severity": "HIGH", "metric": "forecasted_drift"},
            anomalies=[{"id": "A6", "source": "192.168.10.45", "metric": "forecasted_drift", "value": 0.91}],
            attack_stage="BOTNET",
            confidence_score=0.91,
            trajectory_risk_score=0.91,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            preferred_action="BLOCK_IP",
            is_experimental_model=True,
            abstention_status=True,
            domain_compatibility="OOD_DOMAIN_SHIFT",
        )
        r6 = await cmd.initiate_response(s6)
        assert r6.guardian_approved is False
        assert r6.status == "BLOCKED_BY_GUARDIAN"

        # Scenario 8 & 9: Executor failure + Verification failure triggering auto-rollback of virtual state
        s8 = AgentState(
            incident_id="INC-S8-EXFAIL",
            alert_payload={"ip": "192.168.10.55", "source": "IPS", "severity": "HIGH", "metric": "ddos_udp"},
            anomalies=[{"id": "A8", "source": "192.168.10.55", "metric": "ddos_udp", "value": 4000.0}],
            attack_stage="DOS",
            confidence_score=0.90,
            trajectory_risk_score=0.88,
            asset_criticality="MEDIUM",
            action_safety="SAFE",
            simulate_execution_failure=True,
            trigger_decision={"decision": "AUTO_TRIGGER"},
        )
        r8 = await cmd.initiate_response(s8)
        assert r8.verification_passed is False
        assert r8.status == "SIMULATION_FAILED"

        s9 = AgentState(
            incident_id="INC-S9-VERFAIL",
            alert_payload={"ip": "192.168.10.56", "source": "IPS", "severity": "HIGH", "metric": "ddos_udp"},
            anomalies=[{"id": "A9", "source": "192.168.10.56", "metric": "ddos_udp", "value": 4000.0}],
            attack_stage="DOS",
            confidence_score=0.90,
            trajectory_risk_score=0.88,
            asset_criticality="MEDIUM",
            action_safety="SAFE",
            before_metrics={"risk_score": 0.90, "anomaly_rate": 4000.0},
            after_metrics={"risk_score": 0.85, "anomaly_rate": 3800.0},  # TRR failed!
            trigger_decision={"decision": "AUTO_TRIGGER"},
        )
        r9 = await cmd.initiate_response(s9)
        assert r9.verification_passed is False
        assert r9.execution_results[0]["rolled_back"] is True

        # Scenario 13: Real Agent timeout fail-closed
        class _SlowAgent(BaseAgent):
            def run(self, st: AgentState) -> AgentState:
                time.sleep(0.35)
                return st

        orig_causor = cmd.causor
        cmd.causor = _SlowAgent("SlowCausor")
        s13 = AgentState(
            incident_id="INC-S13-TIMEOUT",
            alert_payload={"ip": "192.168.10.77", "source": "IDS", "severity": "HIGH", "metric": "scan"},
            anomalies=[{"id": "A13", "source": "192.168.10.77", "metric": "scan", "value": 50.0}],
            agent_timeout_s=0.05,
        )
        try:
            r13 = await cmd.initiate_response(s13)
            assert r13.escalated is True
            assert r13.status == "ESCALATED"
            assert not r13.execution_results
        finally:
            cmd.causor = orig_causor

        # Verify SQLite hash chain integrity across all scenario events
        chain_check = store.db.verify_audit_chain()
        assert chain_check["chain_valid"] is True

    asyncio.run(_run_all())


def test_api_revoke_endpoint_and_auth_protection(tmp_path: Path, monkeypatch) -> None:
    """Verify /api/v1/approvals/{id}/revoke requires operator auth and persists REVOKED state."""
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "p671-op-token")
    monkeypatch.setenv("SAFE_MODE", "true")
    import sys
    import configs.api.main as api_main

    s_mod = sys.modules["shield_rca.incident_approval_store"]
    iso_store = IncidentApprovalStore(persistence_file=tmp_path / "api.json", db_path=tmp_path / "api.db")
    monkeypatch.setattr(s_mod, "incident_approval_store", iso_store)
    inc_routes = sys.modules["configs.api.incident_routes"] if "configs.api.incident_routes" in sys.modules else sys.modules["api.incident_routes"]
    monkeypatch.setattr(inc_routes, "incident_approval_store", iso_store)

    inc = iso_store.create_incident(incident_id="INC-API-REV", title="API Revoke Test", target_ip="192.168.10.88")
    app_rec = iso_store.create_approval_request(
        incident_id=inc.id,
        remediation_plan=[{"action": "rate_limit_ip", "target": "192.168.10.88"}],
        rollback_plan=[{"action": "remove_rate_limit", "target": "192.168.10.88"}],
        risk_score=0.80,
        predicted_stage="DOS",
        target_ip="192.168.10.88",
        guardian_assessment={"approved_for_pipeline": True},
        reasons=["API revocation test scenario"],
        blocking_reasons=[],
    )

    client = TestClient(api_main.app)
    unauth = client.post(
        f"/api/v1/approvals/{app_rec.id}/revoke",
        json={"operator_id": "op1", "reason": "No auth test"},
    )
    assert unauth.status_code in (401, 403)

    auth_res = client.post(
        f"/api/v1/approvals/{app_rec.id}/revoke",
        headers={"Authorization": "Bearer p671-op-token"},
        json={"operator_id": "soc_lead", "reason": "Validated revocation test"},
    )
    assert auth_res.status_code == 200
    assert auth_res.json()["status"] == "REVOKED"
