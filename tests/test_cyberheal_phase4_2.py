"""Comprehensive Phase 4.2 CyberHeal Tests: SQLite DB, Guardian 18 Checks, Approvals, Simulation, Rollback, NetFlow, RLM & APIs."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app
from shield_rca.agent_orchestrator import CommanderAgent
from shield_rca.blockchain import SimpleBlockchain
from shield_rca.cyberheal.guardian_engine import (
    GuardianDecisionType,
    GuardianSafetyEngine,
    compute_proposal_hash,
)
from shield_rca.cyberheal.simulation_env import SafeSimulationEnvironment
from shield_rca.cyberheal_db import CyberHealDatabase
from shield_rca.incident_approval_store import (
    ApprovalStatus,
    IncidentApprovalStore,
    IncidentStatus,
    InvalidIncidentTransitionError,
    validate_incident_transition,
)
from shield_rca.langgraph_core import AgentState, ExecutorAgent, ShieldLangGraph
from shield_rca.netflow_surrogate.offline_integration import (
    NativeNetFlowPipeline,
    discover_offline_netflow_sources,
)
from shield_rca.post_verification import PostRemediationVerifier, VerificationStatus
from shield_rca.rlm_feedback import (
    RLM_AUTONOMOUS_MUTATION_FORBIDDEN,
    RLMReflectionEngine,
    RLMReviewStatus,
    RLMStore,
)


# ---------------------------------------------------------------------------
# 1. SQLite Database, Schema Migrations, Backup, Recovery & Audit Chain
# ---------------------------------------------------------------------------


def test_sqlite_schema_backup_recovery_and_audit_tamper(tmp_path: Path) -> None:
    db_path = tmp_path / "test_cyberheal.db"
    db = CyberHealDatabase(db_path)

    info = db.get_schema_info()
    assert info["current_version"] == 2
    assert len(info["table_counts"]) == 11

    # Valid transition checks (raises InvalidIncidentTransitionError on invalid jumps)
    validate_incident_transition(IncidentStatus.OPEN, IncidentStatus.INVESTIGATING)
    validate_incident_transition(IncidentStatus.PENDING_APPROVAL, IncidentStatus.BLOCKED_BY_GUARDIAN)
    with pytest.raises(InvalidIncidentTransitionError):
        validate_incident_transition(IncidentStatus.RESOLVED, IncidentStatus.PENDING_APPROVAL)

    # Create incident + append chained audit events
    store = IncidentApprovalStore(persistence_file=tmp_path / "legacy_store.json")
    assert store.db.get_schema_info()["current_version"] == 2

    obs_ts = time.time()
    inc1, dup1 = store.create_or_correlate_incident(
        host_ip="10.20.30.40",
        threat_category="C2_COMMUNICATION",
        evidence_type="WORLD_MODEL_ANOMALY",
        title="Botnet C2 Beacon",
        severity="HIGH",
        risk_score=0.88,
        observation_ts=obs_ts,
    )
    assert dup1 is False

    inc2, dup2 = store.create_or_correlate_incident(
        host_ip="10.20.30.40",
        threat_category="C2_COMMUNICATION",
        evidence_type="WORLD_MODEL_ANOMALY",
        title="Botnet C2 Beacon Repeat",
        severity="HIGH",
        risk_score=0.90,
        observation_ts=obs_ts + 5.0,
    )
    assert dup2 is True
    assert inc2.id == inc1.id

    chain_ok = store.db.verify_audit_chain()
    assert chain_ok["chain_valid"] is True
    assert chain_ok["total_events"] >= 1

    # Online SQLite backup succeeds
    backup_path = tmp_path / "backup_cyberheal.db"
    store.db.create_backup(backup_path)
    assert backup_path.is_file() and backup_path.stat().st_size > 0

    # Crash restart recovery test on REMEDIATING incident
    store.update_incident_status(inc1.id, IncidentStatus.REMEDIATING, enforce_fsm=False)
    rec = store.db.recover_in_flight_after_restart()
    assert inc1.id in rec

    # Tamper audit payload directly in SQLite -> verify_audit_chain detects tampering
    store.db.append_audit_event(inc1.id, "TEST_EVENT_2", "pytest", {"ok": True})
    with store.db.transaction() as conn:
        conn.execute(
            "UPDATE audit_events SET payload_json = ? WHERE seq = 1",
            ('{"tampered": true}',),
        )
    tampered = store.db.verify_audit_chain()
    assert tampered["chain_valid"] is False
    assert tampered["anomalies_detected"] >= 1

    # Local hash ledger tamper check
    chain_file = tmp_path / "ledger.json"
    bc = SimpleBlockchain(ledger_path=str(chain_file))
    bc.store_event_hash({"event": "E1"})
    bc.store_event_hash({"event": "E2"})
    assert bc.verify_chain()["valid"] is True
    bc.chain[1]["data"] = "TAMPERED_HASH"
    assert bc.verify_chain()["valid"] is False


# ---------------------------------------------------------------------------
# 2. Authoritative 18-Check Guardian Engine & Non-Bypass Security
# ---------------------------------------------------------------------------


def test_guardian_engine_all_refusal_and_approval_paths() -> None:
    engine = GuardianSafetyEngine()
    prop_hash = compute_proposal_hash([{"action": "block_ip", "target": "10.0.0.50"}])

    # Unknown / invalid target blocked
    d_invalid = engine.evaluate_proposal(
        proposal_id="P1",
        incident_id="INC-1",
        action_type="BLOCK_IP",
        target_asset="0.0.0.0",
        proposal_hash=prop_hash,
        confidence_score=0.95,
        evidence_count=2,
        action_safety="GUARDED",
    )
    assert d_invalid.final_decision == GuardianDecisionType.INVALID_PROPOSAL
    assert d_invalid.approved_for_pipeline is False

    # Unknown safety prohibits disruptive action
    d_unknown = engine.evaluate_proposal(
        proposal_id="P2",
        incident_id="INC-1",
        action_type="BLOCK_IP",
        target_asset="10.0.0.50",
        proposal_hash=prop_hash,
        confidence_score=0.90,
        evidence_count=2,
        asset_criticality="MEDIUM",
        action_safety="UNKNOWN",
    )
    assert d_unknown.final_decision == GuardianDecisionType.UNKNOWN_SAFETY
    assert d_unknown.approved_for_pipeline is False

    # Low evidence / confidence blocked
    d_low_ev = engine.evaluate_proposal(
        proposal_id="P3",
        incident_id="INC-1",
        action_type="BLOCK_IP",
        target_asset="10.0.0.50",
        proposal_hash=prop_hash,
        confidence_score=0.40,
        evidence_count=0,
        asset_criticality="MEDIUM",
        action_safety="GUARDED",
    )
    assert d_low_ev.final_decision == GuardianDecisionType.INSUFFICIENT_EVIDENCE
    assert d_low_ev.approved_for_pipeline is False

    # Expired proposal blocked
    d_exp = engine.evaluate_proposal(
        proposal_id="P4",
        incident_id="INC-1",
        action_type="RATE_LIMIT_IP",
        target_asset="10.0.0.50",
        proposal_hash=prop_hash,
        expires_ts=time.time() - 60.0,
        confidence_score=0.90,
        evidence_count=2,
        action_safety="GUARDED",
    )
    assert d_exp.final_decision == GuardianDecisionType.EXPIRED_PROPOSAL

    # Hash mismatch integrity failure blocked
    d_hash = engine.evaluate_proposal(
        proposal_id="P5",
        incident_id="INC-1",
        action_type="RATE_LIMIT_IP",
        target_asset="10.0.0.50",
        proposal_hash="sha256:bad",
        expected_hash="sha256:expected",
        confidence_score=0.90,
        evidence_count=2,
        action_safety="GUARDED",
    )
    assert d_hash.final_decision == GuardianDecisionType.INTEGRITY_FAILURE

    # Valid non-disruptive monitor telemetry allowed cleanly
    d_allow = engine.evaluate_proposal(
        proposal_id="P6",
        incident_id="INC-1",
        action_type="MONITOR_TELEMETRY",
        target_asset="10.0.0.50",
        proposal_hash=prop_hash,
        confidence_score=0.80,
        evidence_count=1,
        asset_criticality="LOW",
        action_safety="SAFE",
    )
    assert d_allow.final_decision == GuardianDecisionType.ALLOW_SIMULATION
    assert d_allow.approved_for_pipeline is True


def test_executor_refuses_guardian_blocked_and_unapproved_proposal() -> None:
    executor = ExecutorAgent("Executor")
    blocked_state = AgentState(
        incident_id="INC-BLOCKED-EXEC",
        alert_payload={"ip": "10.0.0.9"},
        remediation_plan=[{"action": "block_ip", "target": "10.0.0.9"}],
        guardian_approved=False,
        guardian_decision_record={"approved_for_pipeline": False, "blocking_reason": "Policy Veto"},
    )
    with pytest.raises(PermissionError, match="Policy Veto"):
        executor.run(blocked_state)

    pending_app_state = AgentState(
        incident_id="INC-NO-APP-EXEC",
        alert_payload={"ip": "10.0.0.9"},
        remediation_plan=[{"action": "block_ip", "target": "10.0.0.9"}],
        requires_human_approval=True,
        approval_status="PENDING",
    )
    with pytest.raises(PermissionError):
        executor.run(pending_app_state)


# ---------------------------------------------------------------------------
# 3. Approval Security, 5-Action Simulation, Verification & Simulated Rollback
# ---------------------------------------------------------------------------


def test_approval_tamper_expiry_and_guardian_veto(tmp_path: Path) -> None:
    store = IncidentApprovalStore(persistence_file=tmp_path / "app.json")
    plan = [{"action": "block_ip", "target": "10.9.9.9"}]

    # Tamper & wrong hash check
    req = store.create_approval_request(
        incident_id="INC-SEC-1",
        remediation_plan=plan,
        rollback_plan=[{"action": "unblock_ip", "target": "10.9.9.9"}],
        risk_score=0.88,
        predicted_stage="INFILTRATION",
        target_ip="10.9.9.9",
        ttl_seconds=60.0,
        guardian_assessment={"approved_for_pipeline": True, "final_decision": "REQUIRE_HUMAN_APPROVAL"},
        reasons=["High-confidence infiltration"],
        blocking_reasons=[],
    )
    with pytest.raises(ValueError, match="does not match recorded plan hash"):
        store.approve(req.id, "SOC_Op", submitted_plan_hash="sha256:tampered")

    # Guardian veto cannot be overridden by approve()
    req_veto = store.create_approval_request(
        incident_id="INC-SEC-2",
        remediation_plan=plan,
        rollback_plan=[],
        risk_score=0.90,
        predicted_stage="IMPACT",
        target_ip="10.0.0.5",
        guardian_assessment={"approved_for_pipeline": False, "blocking_reason": "Protected Asset"},
        reasons=[],
        blocking_reasons=["Protected Asset"],
    )
    with pytest.raises(PermissionError, match="veto"):
        store.approve(req_veto.id, "SOC_Op", submitted_plan_hash=req_veto.plan_hash)

    # Expired approval check
    req_exp = store.create_approval_request(
        incident_id="INC-SEC-3",
        remediation_plan=plan,
        rollback_plan=[],
        risk_score=0.85,
        predicted_stage="DOS",
        target_ip="10.9.9.10",
        ttl_seconds=-1.0,
        guardian_assessment={"approved_for_pipeline": True},
        reasons=["High DOS rate"],
        blocking_reasons=[],
    )
    with pytest.raises(ValueError, match="expired"):
        store.approve(req_exp.id, "SOC_Op", submitted_plan_hash=req_exp.plan_hash)


def test_simulation_all_5_actions_idempotency_verification_and_rollback(tmp_path: Path) -> None:
    db = CyberHealDatabase(tmp_path / "sim.db")
    now = time.time()
    db.upsert_incident({
        "id": "INC-SIM-5",
        "title": "5-Action Simulation Test",
        "incident_type": "PREDICTIVE",
        "severity": "HIGH",
        "status": "REMEDIATING",
        "target_ip": "10.5.5.5",
        "risk_score": 0.90,
        "predicted_stage": "C2_COMMUNICATION",
        "metadata": {},
        "created_at": now,
        "updated_at": now,
    })
    sim = SafeSimulationEnvironment()
    gdec = {"approved_for_pipeline": True, "approval_required": True, "final_decision": "REQUIRE_HUMAN_APPROVAL"}
    app_rec = {"status": "APPROVED", "is_expired": False, "plan_hash": "hash123"}

    exec_ids = []
    for action in ("MONITOR_TELEMETRY", "RATE_LIMIT_IP", "BLOCK_IP", "QUARANTINE_SERVICE", "RESTART_SERVICE"):
        res = sim.execute_simulated_response(
            incident_id="INC-SIM-5",
            proposal_id="PROP-1",
            action_type=action,
            target="10.5.5.5",
            guardian_decision=gdec,
            approval_record=app_rec,
            proposal_hash="hash123",
            idempotency_key=f"idem-{action}",
            db=db,
        )
        assert res.simulation_status == "COMPLETED_SIMULATED"
        assert res.state_before != res.state_after
        exec_ids.append(res.execution_id)

    # Duplicate idempotency key rejected
    dup_res = sim.execute_simulated_response(
        incident_id="INC-SIM-5",
        proposal_id="PROP-1",
        action_type="BLOCK_IP",
        target="10.5.5.5",
        guardian_decision=gdec,
        approval_record=app_rec,
        proposal_hash="hash123",
        idempotency_key="idem-BLOCK_IP",
        db=db,
    )
    assert dup_res.simulation_status == "REJECTED_PREFLIGHT"

    # Simulated verification outcomes
    verifier = PostRemediationVerifier()
    v_ok = verifier.verify_simulation(
        "INC-SIM-5",
        simulation_results=[dup_res.__dict__ | {"simulation_status": "COMPLETED_SIMULATED", "state_before": {"a": 0}, "state_after": {"a": 1}}],
        before_metrics={"risk_score": 0.90},
        after_metrics={"risk_score": 0.15, "_simulated": 1.0},
    )
    assert v_ok["status"] == VerificationStatus.VERIFIED_SIMULATED.value
    assert v_ok["historical_traffic_separated"] is True

    v_replay = verifier.verify_simulation(
        "INC-SIM-5",
        simulation_results=[{"simulation_status": "COMPLETED_SIMULATED", "state_before": {"a": 0}, "state_after": {"a": 1}}],
        before_metrics={"risk_score": 0.90},
        after_metrics=None,
        historical_replay_mode=True,
    )
    assert v_replay["status"] == VerificationStatus.INSUFFICIENT_POST_RESPONSE_EVIDENCE.value

    # Simulated rollback restores virtual state cleanly
    rb_ok = sim.execute_simulated_rollback(exec_ids[-1], db=db, simulate_failure=False)
    assert rb_ok["status"] == "ROLLED_BACK_SIMULATED"
    assert rb_ok["rolled_back"] is True

    # Simulated rollback failure behaves honestly
    rb_fail = sim.execute_simulated_rollback(exec_ids[0], db=db, simulate_failure=True)
    assert rb_fail["status"] == "ROLLBACK_FAILED"
    assert rb_fail["rolled_back"] is False


# ---------------------------------------------------------------------------
# 4. Offline RLM Governance & Native NetFlow Pipeline
# ---------------------------------------------------------------------------


def test_rlm_offline_governance_and_native_netflow_pipeline(tmp_path: Path) -> None:
    assert RLM_AUTONOMOUS_MUTATION_FORBIDDEN is True
    db = CyberHealDatabase(tmp_path / "rlm.db")
    now = time.time()
    db.upsert_incident({
        "id": "INC-RLM-1",
        "title": "RLM Governance Check",
        "incident_type": "PREDICTIVE",
        "severity": "MEDIUM",
        "status": "RESOLVED",
        "target_ip": "10.2.2.2",
        "risk_score": 0.80,
        "predicted_stage": "RECONNAISSANCE",
        "metadata": {},
        "created_at": now,
        "updated_at": now,
    })
    rec = RLMReflectionEngine.reflect_from_agent_state(
        AgentState(
            incident_id="INC-RLM-1",
            alert_payload={"ip": "10.2.2.2"},
            verification_passed=True,
            verification_report={"threat_reduction_ratio": 0.85, "residual_risk": 0.12},
        ),
        store=RLMStore(tmp_path / "rlm.jsonl"),
    )
    db.save_rlm_record({
        "record_id": rec.record_id,
        "incident_id": rec.incident_id,
        "trace_id": rec.trace_id,
        "incident_type": rec.incident_type,
        "identified_weakness": "None",
        "suggested_improvement": rec.reflection.recommendations[0] if rec.reflection.recommendations else "NO_CHANGE",
        "review_status": RLMReviewStatus.PENDING_REVIEW.value,
        "full_record": rec.to_dict(),
        "created_ts": rec.timestamp,
    })
    assert db.update_rlm_review_status(rec.record_id, RLMReviewStatus.ACCEPTED_FOR_RESEARCH.value)
    rows = db.query_all("SELECT review_status FROM reflective_learning_records WHERE record_id = ?", (rec.record_id,))
    assert rows[0]["review_status"] == "ACCEPTED_FOR_RESEARCH"

    # Native NetFlow synthetic 14-D Argus dataframe
    n_rows = 120
    df = pd.DataFrame({
        "StartTime": pd.date_range("2026-01-01", periods=n_rows, freq="1s").astype(str),
        "Dur": np.random.uniform(0.05, 2.0, n_rows),
        "Proto": ["tcp"] * n_rows,
        "SrcAddr": ["192.168.50.10" if i % 4 == 0 else "192.168.50.20" for i in range(n_rows)],
        "Sport": np.random.randint(1024, 65000, n_rows),
        "Dir": ["->"] * n_rows,
        "DstAddr": [f"10.0.0.{i % 25 + 1}" if i % 4 == 0 else "8.8.8.8" for i in range(n_rows)],
        "Dport": [6667 if i % 4 == 0 else 443 for i in range(n_rows)],
        "State": ["FSPA_FSPA"] * n_rows,
        "sTos": [0] * n_rows,
        "dTos": [0] * n_rows,
        "TotPkts": [20 if i % 4 == 0 else 4 for i in range(n_rows)],
        "TotBytes": [4000 if i % 4 == 0 else 400 for i in range(n_rows)],
        "SrcBytes": [3000 if i % 4 == 0 else 200 for i in range(n_rows)],
        "Label": ["flow=From-Botnet-V1" if i % 4 == 0 else "flow=Background" for i in range(n_rows)],
    })
    pipe = NativeNetFlowPipeline()
    out = pipe.analyze_dataframe(df, source_label="pytest_synthetic_argus", correlate_hosts=False)
    assert out["status"] == "COMPLETED_OFFLINE"
    assert out["schema_compatibility"]["extracted_feature_dim"] == 31
    assert out["schema_compatibility"]["world_model_280d_compatible"] is False
    assert out["hosts_evaluated"] == 2


# ---------------------------------------------------------------------------
# 5. FastAPI Phase 4.2 Endpoints & Security Controls
# ---------------------------------------------------------------------------


def test_phase42_fastapi_dossier_correlate_audit_netflow_and_export() -> None:
    from api.security import get_or_create_local_operator_token
    client = TestClient(app)
    client.headers.update({"X-TRINETRA-Token": get_or_create_local_operator_token()})

    # Audit verify endpoint
    r_aud = client.get("/api/v1/audit/verify")
    assert r_aud.status_code == 200
    assert r_aud.json()["safe_mode"] is True
    assert "sqlite_audit_chain" in r_aud.json()

    # Path traversal blocked on netflow analyze
    r_trav = client.post("/api/v1/netflow/analyze", json={"source_path": "C:/Windows/System32/drivers/etc/hosts"})
    assert r_trav.status_code == 403

    # Correlate + execute Guardian-blocked incident (missing target / unsafe or unknown)
    unique_ip = f"10.250.{int(time.time()) % 200}.{(int(time.time() * 10) % 200) + 1}"
    r_corr = client.post(
        "/api/v1/incidents/correlate",
        json={
            "title": f"Phase 4.2 API Correlated Drill {uuid.uuid4().hex[:4]}",
            "target_ip": unique_ip,
            "severity": "HIGH",
            "confidence_score": 0.88,
            "trajectory_risk_score": 0.86,
            "attack_stage": "C2_COMMUNICATION",
            "asset_criticality": "MEDIUM",
            "action_safety": "GUARDED",
            "trigger_decision": "HUMAN_REVIEW",
        },
    )
    assert r_corr.status_code == 201
    inc_id = r_corr.json()["incident"]["id"]

    # Dossier + sub-endpoints
    assert client.get(f"/api/v1/incidents/{inc_id}/dossier").status_code == 200
    assert client.get(f"/api/v1/incidents/{inc_id}/evidence").status_code == 200
    assert client.get(f"/api/v1/incidents/{inc_id}/executions").status_code == 200
    assert client.get(f"/api/v1/incidents/{inc_id}/proposals").status_code == 200
    assert client.get(f"/api/v1/incidents/{inc_id}/guardian").status_code == 200
    assert client.get(f"/api/v1/incidents/{inc_id}/verification").status_code == 200

    # Exports JSON, CSV, MD, PDF
    for fmt in ("json", "csv", "md", "pdf"):
        r_rep = client.get(f"/api/v1/incidents/{inc_id}/report?format={fmt}")
        assert r_rep.status_code == 200
        if fmt == "pdf":
            assert r_rep.content.startswith(b"%PDF-1.4")

    # Unknown incident report -> 404
    assert client.get("/api/v1/incidents/DOES_NOT_EXIST/report").status_code == 404
