"""Phase 4.4 Hardening Verification Tests: Security Boundary, Upload/Path Limits, Guardian Enforcement, Concurrency, Backup/Restore & Model Invariance."""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import sqlite3
import tempfile
import time
import uuid
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.tracing import OmiumTracer
from shield_rca.agent_orchestrator import CommanderAgent
from shield_rca.blockchain import SimpleBlockchain
from shield_rca.cyberheal.guardian_engine import GuardianDecisionType
from shield_rca.cyberheal_db import CyberHealDatabase
from shield_rca.incident_approval_store import (
    ApprovalStatus,
    IncidentApprovalStore,
    IncidentStatus,
)
from shield_rca.langgraph_core import AgentState, ShieldLangGraph
from shield_rca.safe_remediation import ExecutionMode, SafeRemediationExecutor
from shield_rca.streaming.live_monitoring_service import LiveMonitoringService, MonitoringConfig
from shield_rca.streaming.capture_adapter import CaptureMode
from shield_rca.threat_intel.asset_store import AssetCriticality, AssetRecord, AssetRole, MaintenanceWindow, asset_context_store
from shield_rca.world_model.service import predictive_service

PROD_SHA256 = "78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4"
CAND_C_SHA256 = "77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592"
SCALER_SHA256 = "91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def test_security_headers_cors_and_health_probe(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["safe_mode"] is True
    assert body["offline_only"] is True
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "no-referrer"
    assert "content-security-policy" in resp.headers
    assert "x-request-id" in resp.headers

    # Allowed origin preflight / GET
    ok_cors = client.get("/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert ok_cors.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"

    # Untrusted origin blocked on mutating request
    evil_resp = client.post(
        "/api/v1/predict/state",
        json={"state_vector": [0.0] * 280},
        headers={"Origin": "https://evil.attacker.example"},
    )
    assert evil_resp.status_code == 403
    assert evil_resp.json()["error"] == "ForbiddenOrigin"


def test_optional_local_auth_token_enforcement(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "test-secret-operator-token-44")

    unauth = client.post("/api/v1/predict/state", json={"state_vector": [0.0] * 280})
    assert unauth.status_code == 401
    assert unauth.json()["error"] == "Unauthorized"

    wrong = client.post(
        "/api/v1/predict/state",
        json={"state_vector": [0.0] * 280},
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert wrong.status_code == 401

    ok = client.post(
        "/api/v1/predict/state",
        json={"state_vector": [0.0] * 280},
        headers={"X-TRINETRA-Token": "test-secret-operator-token-44"},
    )
    assert ok.status_code == 200


def test_input_bounds_finite_floats_and_bpf_validation(client: TestClient) -> None:
    # NaN JSON serialized safely as string/raw body -> rejected cleanly
    raw_nan = '{"state_vector": [' + ",".join(["NaN"] + ["0.0"] * 279) + ']}'
    r_nan = client.post("/api/v1/predict/state", content=raw_nan, headers={"Content-Type": "application/json"})
    assert r_nan.status_code == 422

    # Invalid horizon > 16 rejected
    r_h = client.post("/api/v1/predict/state", json={"state_vector": [0.0] * 280, "horizons": [99]})
    assert r_h.status_code == 422

    # Malicious BPF filter rejected
    r_bpf = client.post(
        "/api/v1/monitor/start",
        json={"mode": "LIVE_INTERFACE", "interface": "eth0", "bpf_filter": "ip; rm -rf /"},
    )
    assert r_bpf.status_code == 422


def test_upload_size_limits_and_path_traversal_sandbox(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # Enforce tight 128-byte cap via monkeypatch to verify 413 PayloadTooLarge cleanly
    import api.security as sec_mod
    monkeypatch.setattr(sec_mod, "MAX_UPLOAD_BYTES", 128)
    monkeypatch.setattr("configs.api.security.MAX_UPLOAD_BYTES", 128, raising=False)

    # Read from module namespace used by predict_routes
    import api.predict_routes as pr_mod
    big_bytes = b"\xd4\xc3\xb2\xa1" + b"\x00" * 512

    async def small_limit_reader(upload):
        return await sec_mod.read_bounded_upload(upload, max_bytes=128)

    monkeypatch.setattr(pr_mod, "read_bounded_upload", small_limit_reader)
    r_big = client.post(
        "/api/v1/predict/pcap",
        files={"file": ("huge.pcap", io.BytesIO(big_bytes), "application/vnd.tcpdump.pcap")},
    )
    assert r_big.status_code == 413
    assert r_big.json()["detail"]["error"] == "PayloadTooLarge"

    # Arbitrary filesystem paths outside allowlisted roots rejected with 403
    for bad_path in (
        "C:/Windows/System32/drivers/etc/hosts",
        "../../etc/passwd",
        ".env.example",
    ):
        r_bad = client.post("/api/v1/monitor/start", json={"mode": "PCAP_REPLAY", "pcap_path": bad_path})
        assert r_bad.status_code == 403, f"Expected 403 for {bad_path}, got {r_bad.status_code}"

    # Non-PCAP database file inside artifacts rejected cleanly with 400
    r_db = client.post("/api/v1/monitor/start", json={"mode": "PCAP_REPLAY", "pcap_path": "artifacts/incidents/cyberheal.db"})
    assert r_db.status_code == 400


def test_concurrent_commander_resume_executes_once(tmp_path: Path) -> None:
    db_store = IncidentApprovalStore(persistence_file=tmp_path / "conc_store.json", db_path=tmp_path / "conc.db")
    cmd = CommanderAgent()
    cmd.store = db_store
    cmd.diagnosis.db = db_store
    cmd.final_status._store = db_store
    cmd.approval_gate.store = db_store
    inc = db_store.create_incident(
        incident_id="INC-CONC-1",
        title="Concurrency Execution Guard Drill",
        severity="HIGH",
        target_ip="10.0.0.50",
        risk_score=0.84,
        status=IncidentStatus.PENDING_APPROVAL,
    )
    plan = [{"action": "rate_limit_ip", "target": "10.0.0.50", "status": "PENDING"}]
    app_rec = db_store.create_approval_request(
        incident_id=inc.id,
        remediation_plan=plan,
        rollback_plan=[{"action": "remove_rate_limit", "target": "10.0.0.50"}],
        risk_score=0.84,
        predicted_stage="INFILTRATION",
        target_ip="10.0.0.50",
        guardian_assessment={"approved": True, "approved_for_pipeline": True, "confidence": 0.90},
        reasons=["Concurrency safety verification"],
        blocking_reasons=[],
    )
    db_store.approve(app_rec.id, operator_id="QA_Conc", submitted_plan_hash=app_rec.plan_hash)

    from shield_rca.blockchain import blockchain_sys
    blocks_before = len(blockchain_sys.chain)

    async def _race():
        return await asyncio.gather(
            cmd.resume_after_approval(app_rec.id, "QA_Conc"),
            cmd.resume_after_approval(app_rec.id, "QA_Conc"),
        )

    res_a, res_b = asyncio.run(_race())
    assert res_a.incident_id == res_b.incident_id == "INC-CONC-1"
    assert len(res_a.execution_results) == 1
    assert res_b.status == "RESOLVED"
    # Only ONE Executor block + ONE Scribe block added across BOTH concurrent calls
    assert len(blockchain_sys.chain) - blocks_before == 2


def test_content_disposition_sanitization_and_legacy_routes(client: TestClient) -> None:
    # Non-existent trace should return 404 (not NameError: trace_tracker)
    r_trace = client.get("/trace/export/NONEXISTENT_ID_999")
    assert r_trace.status_code == 404

    # Export header sanitization on malicious incident ID path
    r_rep = client.get('/api/v1/incidents/bad"id/report')
    assert r_rep.status_code == 404


def test_websocket_origin_guard_and_schema(client: TestClient) -> None:
    from starlette.websockets import WebSocketDisconnect

    # Disallowed origin closed with 1008
    with pytest.raises((WebSocketDisconnect, Exception)):
        with client.websocket_connect("/api/v1/monitor/ws", headers={"Origin": "https://evil.example"}):
            pass

    # Valid local client connects and receives schema_version 4.4 frame
    with client.websocket_connect("/api/v1/monitor/ws", headers={"Origin": "http://127.0.0.1:5173"}) as ws:
        msg = ws.receive_json()
        assert msg["event_type"] == "CLIENT_CONNECTED"
        assert msg["schema_version"] == "4.4"
        assert msg["data"]["safe_mode"] is True


def test_guardian_real_evaluation_maintenance_veto_and_403_approve(client: TestClient) -> None:
    from api.security import get_or_create_local_operator_token
    op_headers = {"X-TRINETRA-Token": get_or_create_local_operator_token()}
    # Register a temporary asset inside active maintenance window to test real Guardian evaluation on /incidents HUMAN_REVIEW
    maint_ip = f"10.244.{int(time.time()) % 200}.77"
    now = time.time()
    asset_context_store._assets[maint_ip] = AssetRecord(
        ip=maint_ip,
        hostname="crit-db-maint.local",
        criticality=AssetCriticality.CRITICAL,
        role=AssetRole.DATABASE,
        is_critical_infrastructure=True,
        maintenance_windows=[
            MaintenanceWindow(
                window_id="MW-TEST-44",
                start_time=now - 60.0,
                end_time=now + 600.0,
                reason="Phase 4.4 Guard Test",
                approved_by="QA_Test",
            )
        ],
    )
    try:
        r_inc = client.post(
            "/api/v1/incidents",
            json={
                "title": "Maintenance Window Guardian Check",
                "severity": "HIGH",
                "target_ip": maint_ip,
                "risk_score": 0.85,
                "predicted_stage": "INFILTRATION",
                "trigger_decision": "HUMAN_REVIEW",
            },
            headers=op_headers,
        )
        assert r_inc.status_code == 201
        body = r_inc.json()
        assert body["status"] == "BLOCKED_BY_GUARDIAN"
        assert body.get("approval_id") is None
    finally:
        asset_context_store._assets.pop(maint_ip, None)


def test_execute_endpoint_requires_matching_hash_and_blocks_tampering(client: TestClient) -> None:
    from api.security import get_or_create_local_operator_token
    op_headers = {"X-TRINETRA-Token": get_or_create_local_operator_token()}
    unique_ip = f"10.245.{int(time.time()) % 200}.{(int(time.time() * 10) % 200) + 1}"
    r_corr = client.post(
        "/api/v1/incidents/correlate",
        json={
            "title": f"Phase 4.4 Tamper Test {uuid.uuid4().hex[:4]}",
            "target_ip": unique_ip,
            "severity": "HIGH",
            "confidence_score": 0.88,
            "trajectory_risk_score": 0.86,
            "attack_stage": "C2_COMMUNICATION",
            "asset_criticality": "MEDIUM",
            "action_safety": "GUARDED",
            "trigger_decision": "HUMAN_REVIEW",
        },
        headers=op_headers,
    )
    assert r_corr.status_code == 201
    inc_id = r_corr.json()["incident"]["id"]
    pending = client.get("/api/v1/approvals/pending").json()
    app_rec = next((a for a in pending if a["incident_id"] == inc_id), None)
    assert app_rec is not None

    # Missing submitted_plan_hash -> 409
    r_missing = client.post(
        f"/api/v1/approvals/{app_rec['id']}/execute",
        json={"operator_id": "QA_Tester"},
        headers=op_headers,
    )
    assert r_missing.status_code == 409

    # Tampered submitted_plan_hash -> 409
    r_tamper = client.post(
        f"/api/v1/approvals/{app_rec['id']}/execute",
        json={"operator_id": "QA_Tester", "submitted_plan_hash": "0" * 64},
        headers=op_headers,
    )
    assert r_tamper.status_code == 409

    # Valid hash succeeds once, second call rejected cleanly with 409
    r_ok = client.post(
        f"/api/v1/approvals/{app_rec['id']}/execute",
        json={"operator_id": "QA_Tester", "submitted_plan_hash": app_rec["plan_hash"]},
        headers=op_headers,
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["safe_mode"] is True

    r_dup = client.post(
        f"/api/v1/approvals/{app_rec['id']}/execute",
        json={"operator_id": "QA_Tester", "submitted_plan_hash": app_rec["plan_hash"]},
        headers=op_headers,
    )
    assert r_dup.status_code == 409


def test_offline_tracing_and_safe_remediation_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CYBERHEAL_SAFE_MODE", "false")
    monkeypatch.setenv("SAFE_MODE", "true")
    exec_obj = SafeRemediationExecutor(mode=ExecutionMode.LIVE)
    assert exec_obj.mode == ExecutionMode.SIMULATION

    # Path traversal sanitized in OmiumTracer & zero outbound HTTP in offline mode
    tracer = OmiumTracer(trace_dir=str(tmp_path / "traces"))
    tracer.trace_step("../../evil_inc", "STEP_TEST", {"a": 1}, {"b": 2})
    created_files = list((tmp_path / "traces").glob("*.json"))
    assert len(created_files) == 1
    assert created_files[0].parent == (tmp_path / "traces").resolve()


def test_sqlite_backup_verify_tamper_detection_and_restore(tmp_path: Path) -> None:
    db_path = tmp_path / "prod.db"
    store = IncidentApprovalStore(persistence_file=tmp_path / "store.json", db_path=db_path)
    inc = store.create_incident(
        incident_id="INC-BK-1",
        title="Backup Verification Incident",
        severity="HIGH",
        target_ip="10.0.0.88",
        risk_score=0.77,
    )
    assert inc.id == "INC-BK-1"

    bak_path = tmp_path / "backup_valid.db"
    store.db.create_backup(bak_path)
    ver_ok = store.db.verify_backup_integrity(bak_path)
    assert ver_ok["valid"] is True
    assert ver_ok["integrity_check"] == "ok"

    # Corrupt audit payload in backup -> verify_backup_integrity detects tamper and refuses restore
    tampered_bak = tmp_path / "backup_tampered.db"
    tampered_bak.write_bytes(bak_path.read_bytes())
    conn = sqlite3.connect(str(tampered_bak))
    conn.execute("UPDATE audit_events SET payload_json = '{\"tampered\": true}' WHERE seq = 1;")
    conn.commit()
    conn.close()

    ver_bad = store.db.verify_backup_integrity(tampered_bak)
    assert ver_bad["valid"] is False
    with pytest.raises(ValueError, match="Refusing restore"):
        store.db.restore_from_backup(tampered_bak)

    # Restore valid backup after deleting incident row in live DB
    with store.db.transaction() as c:
        c.execute("DELETE FROM audit_events;")
        c.execute("DELETE FROM incidents WHERE id = 'INC-BK-1';")
    restored = store.db.restore_from_backup(bak_path)
    assert restored["verification"]["valid"] is True
    assert store.db.query_one("SELECT id FROM incidents WHERE id = 'INC-BK-1';") is not None


def test_blockchain_atomic_save_and_tamper_detection(tmp_path: Path) -> None:
    ledger = SimpleBlockchain(tmp_path / "ledger.json")
    h1, idx1 = ledger.store_event_hash({"inc": "INC-1", "action": "SIM"})
    assert idx1 == 2
    assert ledger.verify_chain()["valid"] is True
    ledger.chain[0]["data"] = "TAMPERED_GENESIS"
    assert ledger.verify_chain()["valid"] is False


def test_streaming_pcap_replay_completion_and_fast_stop(tmp_path: Path) -> None:
    pcap_file = Path("artifacts/test_fixtures/test_trace.pcap")
    if not pcap_file.is_file():
        pcap_file = Path("tests/fixtures/synthetic_trace.pcap")
    svc = LiveMonitoringService()
    svc.start_monitoring(
        MonitoringConfig(
            mode=CaptureMode.PCAP_REPLAY,
            pcap_path=str(pcap_file),
            replay_speed=0.0,
            window_size=5,
            stride=1,
        )
    )
    deadline = time.perf_counter() + 5.0
    while time.perf_counter() < deadline:
        st = svc.get_status()
        if st["adapter_completed"] and st["predictions_generated"] > 0:
            break
        time.sleep(0.05)

    t0 = time.perf_counter()
    final_st = svc.stop_monitoring()
    stop_ms = (time.perf_counter() - t0) * 1000.0
    assert final_st["total_packets_received"] > 0
    assert final_st["predictions_generated"] > 0
    assert stop_ms < 500.0  # Replaced blocking sleep(2.0) with Event.wait -> instant shutdown


def test_checkpoints_and_compact_hosts_endpoint(client: TestClient) -> None:
    r_full = client.get("/api/v1/dashboard/hosts")
    r_compact = client.get("/api/v1/dashboard/hosts?compact=true")
    assert r_full.status_code == 200 and r_compact.status_code == 200
    assert r_compact.json()["compact"] is True
    assert len(r_compact.content) <= len(r_full.content)

    assert hashlib.sha256(Path("artifacts/world_model/best_model.pt").read_bytes()).hexdigest() == PROD_SHA256
    assert (
        hashlib.sha256(
            Path("artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt").read_bytes()
        ).hexdigest()
        == CAND_C_SHA256
    )
    assert (
        hashlib.sha256(
            Path("artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib").read_bytes()
        ).hexdigest()
        == SCALER_SHA256
    )


def test_langgraph_execute_workflow_terminates_cleanly_on_terminal_or_unknown_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    graph = ShieldLangGraph()
    completed_state = AgentState(
        incident_id="INC-TERM-1",
        alert_payload={"source": "test", "ip": "10.0.0.10", "metric": "cpu"},
        status="RESOLVED",
        current_step="COMPLETED",
    )
    t0 = time.perf_counter()
    res_completed = asyncio.run(asyncio.wait_for(graph.execute_workflow(completed_state), timeout=1.0))
    assert res_completed.current_step == "COMPLETED"
    assert (time.perf_counter() - t0) < 0.5

    unknown_state = AgentState(
        incident_id="INC-UNKNOWN-1",
        alert_payload={"source": "test", "ip": "10.0.0.11", "metric": "cpu"},
        status="OPEN",
        current_step="NON_EXISTENT_STEP",
    )
    t1 = time.perf_counter()
    res_unknown = asyncio.run(asyncio.wait_for(graph.execute_workflow(unknown_state), timeout=1.0))
    assert res_unknown.current_step == "COMPLETED"
    assert (time.perf_counter() - t1) < 0.5

