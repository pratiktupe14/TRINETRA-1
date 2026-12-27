"""TRINETRA v2.0 Phase 7.1 Endpoint Intelligence Validation Tests."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from shield_rca.v2.endpoint import (
    EndpointAnomalyDetector,
    EndpointIntelligenceService,
    EndpointTelemetryStore,
    FileIntegrityMonitor,
    NetworkEndpointCorrelator,
    collect_antivirus_posture,
    collect_device_info,
    collect_firewall_posture,
    collect_resources,
)
from shield_rca.v2.endpoint.collectors import _run_collector_safe
from shield_rca.v2.endpoint_schema import CollectionPermissionStatus, EvidenceProvenance
from shield_rca.v2.guardian_v2 import ExecutionMode, GuardianV2PolicyEngine
from shield_rca.v2 import ResponseActionContract, ResponseActionType, RiskClassification


def test_device_registration_duplicate_and_restart_recovery(tmp_path):
    db_file = tmp_path / "ep.db"
    s1 = EndpointTelemetryStore(db_path=db_file)
    dev = collect_device_info().data
    r1 = s1.register_device(dev)
    assert r1["duplicate_handled"] is False
    r2 = s1.register_device(dev)
    assert r2["duplicate_handled"] is True
    assert s1.integrity_check() == "ok"

    # Restart recovery: open fresh store against same SQLite file
    s2 = EndpointTelemetryStore(db_path=db_file)
    assert len(s2.list_devices()) == 1


def test_fim_create_modify_delete_and_scope_protection(tmp_path):
    mon_dir = tmp_path / "fim_target"
    mon_dir.mkdir()
    sample = mon_dir / "config.txt"
    sample.write_text("v1", encoding="utf-8")

    fim = FileIntegrityMonitor()
    fim.register_root(mon_dir)
    assert fim.scan_all() == []

    # Modify, create, delete
    sample.write_text("v2-modified", encoding="utf-8")
    created = mon_dir / "added.txt"
    created.write_text("new", encoding="utf-8")
    evs1 = {e["event_type"] for e in fim.scan_all()}
    assert {"MODIFIED", "CREATED"}.issubset(evs1)

    created.unlink()
    evs2 = {e["event_type"] for e in fim.scan_all()}
    assert "DELETED" in evs2

    # Refuse monitoring root drive
    with pytest.raises(ValueError):
        fim.register_root(Path(mon_dir.anchor))


def test_anomaly_detector_warmup_and_cooldown():
    det = EndpointAnomalyDetector(warmup_samples=8, cooldown_s=60.0, z_threshold=3.5)
    t0 = time.time()
    for i in range(8):
        assert det.observe("cpu_percent", 20.0 + (i % 2), now_ts=t0 + i) is None
    hit = det.observe("cpu_percent", 95.0, now_ts=t0 + 20)
    assert hit is not None and hit["classification"] == "STATISTICAL_ANOMALY_NOT_CONFIRMED_THREAT"
    # Cooldown suppresses immediate repeat
    assert det.observe("cpu_percent", 96.0, now_ts=t0 + 25) is None


def test_collector_isolation_and_permission_handling():
    def _boom():
        raise RuntimeError("simulated crash")

    def _deny():
        raise PermissionError("access denied")

    e1 = _run_collector_safe("boom", _boom)
    assert e1.status == "ERROR" and "boom_error" in e1.missing_features
    e2 = _run_collector_safe("deny", _deny)
    assert e2.status == "INSUFFICIENT_PERMISSIONS" and e2.permission_status == CollectionPermissionStatus.DENIED


def test_posture_resources_correlation_and_service_lifecycle(tmp_path):
    res_env = collect_resources()
    assert res_env.status == "OK"
    assert res_env.data["ram_total_gb"] > 0

    av = collect_antivirus_posture()
    fw = collect_firewall_posture()
    assert av.data["posture"] in ("HEALTHY", "DEGRADED", "DISABLED", "UNAVAILABLE", "UNKNOWN", "INSUFFICIENT_PERMISSIONS")
    assert fw.data["posture"] in ("HEALTHY", "DEGRADED", "DISABLED", "UNAVAILABLE", "UNKNOWN", "INSUFFICIENT_PERMISSIONS")

    svc = EndpointIntelligenceService(store=EndpointTelemetryStore(db_path=tmp_path / "svc.db"))
    snap = svc.collect_once()
    assert snap["encoded_state"]["network_280d_compatible"] is False
    tree = svc.get_process_tree()
    assert tree["total"] > 0
    corr = svc.get_correlation()
    assert corr["remediation_authorized"] is False
    alert = svc.build_cyberheal_endpoint_alert()
    assert alert["remediation_authorized"] is False and alert["execution_mode"] == "SIMULATION"

    st = svc.start(interval_s=30.0)
    assert st["status"] == "STARTED"
    assert svc.stop()["status"] == "STOPPED"


def test_endpoint_api_auth_and_guardian_block(tmp_path, monkeypatch):
    monkeypatch.setenv("TRINETRA_ENDPOINT_DB_PATH", str(tmp_path / "api_ep.db"))
    monkeypatch.setenv("TRINETRA_OPERATOR_TOKEN_PATH", str(tmp_path / "op_tok.txt"))
    from api.main import app
    from api.security import get_or_create_local_operator_token

    with TestClient(app) as client:
        assert client.get("/api/v1/endpoint/overview").status_code == 200
        assert client.get("/api/v1/endpoint/devices").status_code == 200
        assert client.get("/api/v1/endpoint/processes").status_code == 200
        assert client.get("/api/v1/endpoint/services").status_code == 200
        assert client.get("/api/v1/endpoint/posture").status_code == 200
        # Unauthenticated mutations MUST return 401
        assert client.post("/api/v1/endpoint/start", json={"interval_s": 10}).status_code == 401
        assert client.post("/api/v1/endpoint/stop").status_code == 401
        assert client.post("/api/v1/endpoint/fim/roots", json={"root_path": str(tmp_path), "authorized": True}).status_code == 401
        # Authorized FIM without explicit consent returns 403
        tok = get_or_create_local_operator_token()
        assert client.post(
            "/api/v1/endpoint/fim/roots",
            headers={"X-TRINETRA-Token": tok},
            json={"root_path": str(tmp_path), "authorized": False},
        ).status_code == 403

    # Guardian blocks host remediation from endpoint anomaly
    g = GuardianV2PolicyEngine()
    g.register_authorized_target("LOCAL-TEST")
    act = ResponseActionContract(
        incident_id="INC-EP-1",
        authorized_target="LOCAL-TEST",
        action_type=ResponseActionType.FIREWALL_RULE_BLOCK,
        reason="Endpoint anomaly only",
        expected_outcome="Blocked",
        risk_classification=RiskClassification.HIGH,
    )
    assert not g.evaluate(act, requested_mode=ExecutionMode.HUMAN_APPROVED_HOST, approval_present=True).allowed


def test_protected_v1_hashes_preserved():
    manifest = json.loads(Path("docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json").read_text(encoding="utf-8"))
    for rel, info in manifest["protected_artifacts"].items():
        actual = hashlib.sha256(Path(rel).read_bytes()).hexdigest()
        assert actual == info["sha256"], f"Protected artifact altered: {rel}"
