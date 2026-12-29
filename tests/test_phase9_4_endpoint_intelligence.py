"""Comprehensive isolated tests for TRINETRA v3.0 Phase 9.4 Endpoint Intelligence."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from shield_rca.v3.endpoint_intelligence.app_health import assess_application_health
from shield_rca.v3.endpoint_intelligence.authorization import is_collector_authorized
from shield_rca.v3.endpoint_intelligence.baselines_anomaly import CausalBehaviouralBaseline
from shield_rca.v3.endpoint_intelligence.collectors_adapter import (
    make_stable_process_key,
    read_linux_events_offline,
    read_windows_events_safe,
)
from shield_rca.v3.endpoint_intelligence.file_integrity_v3 import compare_fim_directory, create_fim_baseline
from shield_rca.v3.endpoint_intelligence.models import AnomalyCategory, AppHealthState
from shield_rca.v3.endpoint_intelligence.privacy import pseudonymize_identifier, redact_mapping, validate_fim_path
from shield_rca.v3.endpoint_intelligence.service import EndpointIntelligenceV3Service

OP_TOKEN = "trinetra-phase9-4-token"
AUTH = {"X-TRINETRA-Token": OP_TOKEN}


def test_default_collection_disabled_and_authorization_lifecycle(tmp_path: Path):
    svc = EndpointIntelligenceV3Service(tmp_path, db_path=tmp_path / "ep.sqlite")
    allowed, reason, _ = is_collector_authorized(svc.repo, svc.endpoint_ref, "resource_monitor")
    assert allowed is False
    assert reason == "COLLECTION_DISABLED"

    snap_denied = svc.collect_authorized_snapshot(collectors=["resource_monitor"])
    assert "resource_monitor" in snap_denied["denied"]
    assert not snap_denied["collected"]

    auth = svc.create_auth(allowed_collectors=["resource_monitor"], purpose="Unit test snapshot")
    assert auth["state"] == "DRAFT"
    svc.transition_auth(auth["authorization_id"], "PENDING", "op", "submit")
    svc.transition_auth(auth["authorization_id"], "APPROVED", "op", "approve")
    svc.transition_auth(auth["authorization_id"], "ACTIVE", "op", "activate")
    allowed2, reason2, _ = is_collector_authorized(svc.repo, svc.endpoint_ref, "resource_monitor")
    assert allowed2 is True and reason2 == "AUTHORIZED"

    # Unlisted collector remains denied
    allowed_proc, _, _ = is_collector_authorized(svc.repo, svc.endpoint_ref, "process_monitor")
    assert allowed_proc is False

    # Stop & revoke
    svc.transition_auth(auth["authorization_id"], "STOPPED", "op", "stop")
    assert is_collector_authorized(svc.repo, svc.endpoint_ref, "resource_monitor")[0] is False
    svc.transition_auth(auth["authorization_id"], "REVOKED", "op", "revoke")
    with pytest.raises(ValueError):
        svc.transition_auth(auth["authorization_id"], "ACTIVE", "op", "cannot reactivate revoked")


def test_privacy_redaction_pseudonymization_and_fim_guards(tmp_path: Path):
    p1 = pseudonymize_identifier("MY-HOST-01")
    assert p1.startswith("ep_") and "MY-HOST" not in p1
    red, changed = redact_mapping({"password": "abc", "msg": "token=xyz email=a@b.com"})
    assert changed is True
    assert red["password"] == "[REDACTED]"
    assert "[REDACTED]" in red["msg"] and "[EMAIL_REDACTED]" in red["msg"]

    root = tmp_path / "allowed"
    root.mkdir()
    ok_db, _ = validate_fim_path(root / "cyberheal.db", [root])
    assert ok_db is False
    ok_out, _ = validate_fim_path(tmp_path / "outside.txt", [root])
    assert ok_out is False
    ok_env, _ = validate_fim_path(root / ".env", [root])
    assert ok_env is False

    svc = EndpointIntelligenceV3Service(tmp_path, db_path=tmp_path / "ep.sqlite")
    f = root / "app.conf"
    f.write_text("mode=safe\n", encoding="utf-8")
    bl = create_fim_baseline(svc.repo, endpoint_ref=svc.endpoint_ref, target_dir=root, allowed_roots=[root])
    f.write_text("mode=changed\n", encoding="utf-8")
    (root / "added.txt").write_text("hi", encoding="utf-8")
    diff = compare_fim_directory(svc.repo, endpoint_ref=svc.endpoint_ref, baseline_id=bl["baseline_id"], baseline_manifest=bl["manifest"], target_dir=root, allowed_roots=[root])
    assert diff["changes_detected"] == 2
    assert {e["change_type"] for e in diff["events"]} == {"MODIFIED", "CREATED"}


def test_causal_baseline_warmup_anomaly_freeze_and_pid_reuse():
    cb = CausalBehaviouralBaseline(warmup_samples=8, window_size=40)
    for i in range(8):
        r = cb.observe("ep1", "cpu_percent", 20.0 + (i % 2), now_ts=100 + i)
        assert r["category"] == AnomalyCategory.WARMING_UP.value
    assert cb.observe("ep1", "cpu_percent", 20.5, now_ts=110)["category"] == AnomalyCategory.NORMAL.value
    spike = cb.observe("ep1", "cpu_percent", 96.0, now_ts=120)
    assert spike["category"] in {AnomalyCategory.HEALTH_DEGRADATION.value, AnomalyCategory.UNUSUAL.value, AnomalyCategory.REVIEW_REQUIRED.value}
    assert spike["evidence"]["is_attack_probability"] is False
    assert spike["evidence"]["baseline_frozen"] is True
    assert cb.observe("ep1", "cpu_percent", None, now_ts=130)["category"] == AnomalyCategory.INSUFFICIENT_EVIDENCE.value
    assert make_stable_process_key(42, 100.0, "a.exe") != make_stable_process_key(42, 200.0, "a.exe")


def test_app_health_windows_linux_adapters_and_bridges(tmp_path: Path):
    assert assess_application_health(endpoint_ref="ep", app_name="a", is_running=True)["health_state"] == AppHealthState.HEALTHY.value
    assert assess_application_health(endpoint_ref="ep", app_name="a", is_running=False)["health_state"] == AppHealthState.UNAVAILABLE.value
    assert assess_application_health(endpoint_ref="ep", app_name="a", is_running=None)["health_state"] == AppHealthState.INSUFFICIENT_EVIDENCE.value
    win = read_windows_events_safe("Application")
    assert win["status"] in {"AVAILABLE", "DEPENDENCY_MISSING", "INSUFFICIENT_PERMISSIONS", "UNSUPPORTED_PLATFORM", "UNSUPPORTED"}
    ds = Path(r"D:\TRINETRA\dataset")
    if ds.exists():
        lnx = read_linux_events_offline(ds, "loghub_openssh", max_events=5)
        assert len(lnx["events"]) == 5

    svc = EndpointIntelligenceV3Service(tmp_path, db_path=tmp_path / "ep.sqlite")
    wm = svc.get_world_model_interface()
    assert wm["legacy_280d_altered"] is False
    assert wm["legacy_31d_65d_altered"] is False
    assert wm["training_performed"] is False
    kg = svc.get_knowledge_context()
    assert kg["published_to_public_kg"] is False


def test_endpoint_v3_api_auth_and_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", OP_TOKEN)
    monkeypatch.setenv("TRINETRA_ENDPOINT_V3_DB_PATH", str(tmp_path / "ep_api.sqlite"))
    monkeypatch.setenv("TRINETRA_DATASET_ROOT", r"D:\TRINETRA\dataset")
    import sys
    cfg = str(Path(__file__).resolve().parents[1] / "configs")
    if cfg not in sys.path:
        sys.path.insert(0, cfg)
    from api.v3_endpoint_intelligence_routes import v3_endpoint_intel_router
    app = FastAPI()
    app.include_router(v3_endpoint_intel_router)
    client = TestClient(app)

    assert client.get("/api/v3/endpoint-intelligence/overview").status_code == 200
    assert client.get("/api/v3/endpoint-intelligence/overview").json()["collection_status"] == "COLLECTION_DISABLED"
    assert client.get("/api/v3/endpoint-intelligence/processes").status_code == 401
    assert client.post("/api/v3/endpoint-intelligence/authorizations", json={"allowed_collectors": ["resource_monitor"], "purpose": "test"}).status_code == 401
    assert client.post("/api/v3/endpoint-intelligence/collect/snapshot", json={}).status_code == 401
    assert client.get("/api/v3/endpoint-intelligence/processes", headers=AUTH).status_code == 200
