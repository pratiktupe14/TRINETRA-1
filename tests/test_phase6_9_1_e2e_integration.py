"""Phase 6.9.1 End-to-End Integration & Regression Test Suite.

Validates all Phase 6.9.1 backend, database, CyberHeal agent orchestration,
Guardian, RLM governance, Shadow Candidate G/C loading, observability,
and end-to-end API integrations strictly inside isolated temp directories.
"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def isolated_env(tmp_path, monkeypatch):
    db_path = tmp_path / "cyberheal.db"
    store_json = tmp_path / "incident_store.json"
    rlm_path = tmp_path / "learning_records.jsonl"
    exp_path = tmp_path / "experiences.json"
    rec_path = tmp_path / "recommendations.json"
    shadow_db = tmp_path / "shadow.db"
    tok_file = tmp_path / "op_token.txt"

    monkeypatch.setenv("TRINETRA_DB_PATH", str(db_path))
    monkeypatch.setenv("TRINETRA_INCIDENT_STORE_JSON", str(store_json))
    monkeypatch.setenv("TRINETRA_RLM_PATH", str(rlm_path))
    monkeypatch.setenv("TRINETRA_EXPERIENCE_STORE_PATH", str(exp_path))
    monkeypatch.setenv("TRINETRA_RECOMMENDATION_REGISTRY_PATH", str(rec_path))
    monkeypatch.setenv("TRINETRA_SHADOW_DB_PATH", str(shadow_db))
    monkeypatch.setenv("TRINETRA_OPERATOR_TOKEN_PATH", str(tok_file))
    monkeypatch.setenv("SAFE_MODE", "true")
    monkeypatch.setenv("CYBERHEAL_SAFE_MODE", "true")
    return tmp_path


def test_cyberheal_db_fixes_and_restart_recovery(isolated_env):
    from shield_rca.cyberheal_db import CyberHealDatabase

    db = CyberHealDatabase(db_path=isolated_env / "unit_db.sqlite")
    db.upsert_incident(
        {
            "id": "INC-P691-1",
            "title": "DDoS Surge",
            "severity": "HIGH",
            "status": "INVESTIGATING",
            "incident_type": "PREDICTIVE",
            "target_ip": "10.0.0.5",
            "source_ip": "198.51.100.7",
            "risk_score": 0.88,
            "predicted_stage": "IMPACT",
            "evidence_summary": {"description": "SYN flood burst"},
            "model_provenance": {"model_version": "production_residual_mlp"},
        },
        dedup_key="dedup-a",
        source_session="replay_sess_9",
    )
    # Upsert update updates mutable provenance/session/dedup fields
    db.upsert_incident(
        {
            "id": "INC-P691-1",
            "title": "DDoS Surge Updated",
            "severity": "CRITICAL",
            "status": "INVESTIGATING",
            "incident_type": "PREDICTIVE",
            "target_ip": "10.0.0.5",
            "source_ip": "198.51.100.8",
            "risk_score": 0.92,
            "predicted_stage": "IMPACT",
            "evidence_summary": {"description": "SYN flood burst"},
            "model_provenance": {"model_version": "production_residual_mlp", "ood_status": "IN_DISTRIBUTION"},
        },
        dedup_key="dedup-b",
        source_session="replay_sess_10",
    )
    rows = db.query_incidents_filtered(session_id="replay_sess_10", search="198.51.100.8")
    assert len(rows) == 1
    assert rows[0]["dedup_key"] == "dedup-b"
    assert db.find_active_by_dedup_key("dedup-b") is not None

    recovered = db.recover_in_flight_after_restart()
    assert "INC-P691-1" in recovered
    assert db.find_active_by_dedup_key("dedup-b") is None

    integrity = db.run_integrity_check()
    assert integrity["integrity_ok"] is True


def test_agent_orchestrator_io_refs_and_successful_rlm_tracking(isolated_env):
    from shield_rca.agent_orchestrator import CommanderAgent
    from shield_rca.incident_approval_store import IncidentApprovalStore
    from shield_rca.langgraph_core import AgentState

    store = IncidentApprovalStore(db_path=isolated_env / "orch_db.sqlite", persistence_file=isolated_env / "orch_store.json")
    cmd = CommanderAgent(store=store)

    st = AgentState(
        incident_id="INC-ORCH-P691",
        alert_payload={
            "id": "INC-ORCH-P691",
            "ip": "192.168.10.20",
            "source_ip": "203.0.113.44",
            "title": "Confirmed Benign Observation Test",
            "severity": "MEDIUM",
            "source": "CICIDS2017_Replay",
            "replay_session_id": "sess_orch_1",
        },
        incident_type="PREDICTIVE",
        attack_stage="IMPACT",
        trajectory_risk_score=0.82,
        confidence_score=0.88,
        anomalies=[{"metric": "flow_bytes_per_s", "value": 9.1}],
        asset_criticality="MEDIUM",
        action_safety="SAFE",
        trigger_decision={"decision": "AUTO_TRIGGER"},
        preferred_action="RATE_LIMIT_IP",
        historical_replay_mode=True,
    )
    out = asyncio.run(cmd.initiate_response(st))
    assert out.status == "RESOLVED"
    execs = store.db.query_all(
        "SELECT agent_id, status, input_ref_json, output_ref_json FROM agent_executions WHERE incident_id = ? ORDER BY step_order ASC",
        ("INC-ORCH-P691",),
    )
    agent_ids = [e["agent_id"] for e in execs]
    assert "ReflectiveLearningAgent" in agent_ids
    for e in execs:
        out_ref = json.loads(e["output_ref_json"])
        assert "downstream_destination" in out_ref
    inc = store.get_incident("INC-ORCH-P691")
    assert inc is not None
    assert inc.source_ip == "203.0.113.44"
    assert inc.model_provenance.get("model_version") == "production_residual_mlp"


def test_experience_env_and_stage_mapper_initial_access(isolated_env):
    from shield_rca.cyberheal.experience_intelligence import (
        ExperienceEnvironment,
        classify_experience_environment,
    )
    from shield_rca.network_state.state_schema import STATE_FEATURE_DIM, STATE_FEATURE_NAMES
    from shield_rca.world_model.stage_mapper import AttackStage, AttackStageMapper

    env_cls = classify_experience_environment(
        execution_mode="SIMULATION",
        historical_replay_mode=True,
        source="CICIDS2017_Friday",
    )
    assert env_cls == ExperienceEnvironment.HISTORICAL_DATASET

    mapper = AttackStageMapper(normal_drift_threshold=0.01)
    cur = np.zeros(STATE_FEATURE_DIM, dtype=np.float32)
    pred = np.zeros(STATE_FEATURE_DIM, dtype=np.float32)
    idx_syn = STATE_FEATURE_NAMES.index("macro_syn_ack_ratio")
    idx_rst = STATE_FEATURE_NAMES.index("macro_rst_ratio")
    idx_pkt = STATE_FEATURE_NAMES.index("macro_mean_packet_rate")
    pred[idx_syn] = 4.0
    pred[idx_rst] = 3.5
    pred[idx_pkt] = 1.0
    res = mapper.map_stage(cur, pred, horizon=1)
    assert res.stage == AttackStage.INITIAL_ACCESS


def test_shadow_candidate_g_and_c_loading_and_26_model_registry(isolated_env):
    from shield_rca.world_model.research_registry import ResearchModelRegistry
    from shield_rca.world_model.shadow_intelligence_service import ShadowIntelligenceService

    reg = ResearchModelRegistry(".")
    manifest = reg.export_manifest()
    assert manifest["total_registered_models"] == 26
    assert manifest["present_artifacts_count"] == 26

    svc = ShadowIntelligenceService(repo_root=".", db_path=isolated_env / "shadow_g.db")
    rng = np.random.default_rng(7)
    x_seq_280 = rng.normal(0.0, 0.5, size=(8, 280)).astype(np.float32)
    res_g3 = svc.evaluate_sync(
        state_input=x_seq_280,
        domain="joint_domain_a",
        model_override_id="G3_joint_domain_a",
        replay_session_id="test_g3_session",
        observation_ts=time.time(),
        force_evaluate_when_disabled=True,
    )
    assert res_g3["production_unaffected"] is True
    assert res_g3["safe_mode_enforced"] is True
    if res_g3["evaluation_status"] == "PAUSED_RESOURCE_GUARD":
        assert res_g3["abstention_status"] is True
        assert res_g3["model_id"] == "G3_joint_domain_a"
    else:
        assert "G3_joint_domain_a" in res_g3["model_id"]

    # Release cached model memory before loading second experimental model
    svc._model_cache.clear()
    import gc
    gc.collect()

    res_cand_c = svc.evaluate_sync(
        state_input=x_seq_280,
        domain="cic17",
        model_override_id="cand_c_temporal_residual",
        replay_session_id="test_cand_c_session",
        force_evaluate_when_disabled=True,
    )
    assert res_cand_c["production_unaffected"] is True
    assert res_cand_c["safe_mode_enforced"] is True
    if res_cand_c["evaluation_status"] == "PAUSED_RESOURCE_GUARD":
        assert res_cand_c["abstention_status"] is True
        assert res_cand_c["model_id"] == "cand_c_temporal_residual"
    else:
        assert "cand_c_temporal_residual" in res_cand_c["model_id"]


def test_api_observability_webhook_and_netflow_fixes(isolated_env):
    from api.main import app
    from api.security import get_or_create_local_operator_token

    token = get_or_create_local_operator_token()
    with TestClient(app) as client:
        h1 = client.get("/health")
        h2 = client.get("/api/v1/health")
        assert h1.status_code == 200 and h2.status_code == 200
        assert h1.json()["status"] == "ok"

        ov = client.get("/api/v1/dashboard/overview")
        soc = client.get("/api/v1/dashboard/soc-overview")
        assert ov.status_code == 200 and soc.status_code == 200
        assert "shadow_predictions" in ov.json()["kpis"]
        assert "db_integrity_ok" in ov.json()["kpis"]

        sh = client.get("/api/v1/dashboard/system-health")
        assert sh.status_code == 200
        shj = sh.json()
        assert "sqlite_integrity_check" in shj
        assert "npcap_capture_readiness" in shj
        assert "agent_execution_health" in shj
        assert "gpu" in shj["resources"]

        aud = client.get("/api/v1/audit/verify")
        assert aud.status_code == 200
        assert aud.json()["sqlite_integrity_check"]["integrity_ok"] is True

        wh = client.post(
            "/webhook/security-event",
            headers={"X-TRINETRA-Token": token},
            json={"ip": "203.0.113.55", "failedAttempts": 12, "type": "BRUTE_FORCE", "severity": "HIGH", "is_simulated": True},
        )
        assert wh.status_code == 200
        assert wh.json()["status"] == "accepted"
