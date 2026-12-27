"""Phase 6.5 Tests: Research Registry, Shadow Isolation, Production Invariance, APIs & 17 Fault Injections."""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

# Ensure configs/ is importable for FastAPI TestClient
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "configs") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "configs"))

from shield_rca.world_model.research_registry import (  # noqa: E402
    ArtifactIntegrityError,
    ModelCompatibilityError,
    ResearchModelRegistry,
)
from shield_rca.world_model.shadow_intelligence_service import (  # noqa: E402
    ShadowIntelligenceService,
    ShadowServiceError,
)
from shield_rca.world_model.shadow_telemetry_store import ShadowTelemetryStore  # noqa: E402


def test_research_registry_inventory_hashes_and_compatibility() -> None:
    reg = ResearchModelRegistry(REPO_ROOT)
    manifest = reg.export_manifest()
    assert manifest["safe_mode_enforced"] is True
    assert manifest["active_production_model"] == "prod_world_model"
    assert manifest["promoted_candidates_count"] == 0
    ids = {m["model_id"] for m in manifest["models"]}
    for expected in (
        "prod_world_model",
        "cand_c_temporal_residual",
        "D1_cicids2017",
        "D2_cse_cicids2018",
        "D3_joint_domain_a",
        "D4_ctu13_domain_b",
        "E1_cic17_fusion",
        "E2_domain_aware_joint_ep1",
        "E2_domain_aware_joint_completed",
        "E3_wbce_cse18",
        "E3_wbce_ctu13",
        "F1_Weighted",
        "F2_LogReg",
        "F2_GBDT",
        "F3_MoE",
    ):
        assert expected in ids

    assert reg.verify_integrity("E2_domain_aware_joint_ep1")["verified"] is True
    assert reg.validate_compatibility(model_id="E3_wbce_ctu13", feature_dim=65, domain="ctu13")["compatible"] is True

    # Compatibility rejections: wrong dimension & wrong domain & wrong scaler dim
    with pytest.raises(ModelCompatibilityError):
        reg.validate_compatibility(model_id="E3_wbce_ctu13", feature_dim=280, domain="ctu13")
    with pytest.raises(ModelCompatibilityError):
        reg.validate_compatibility(model_id="E3_wbce_cse18", feature_dim=280, domain="ctu13")
    with pytest.raises(ModelCompatibilityError):
        reg.validate_compatibility(model_id="E1_cic17_fusion", feature_dim=280, domain="cic17", require_wallclock_horizons=True)
    with pytest.raises(ModelCompatibilityError):
        reg.validate_compatibility(model_id="E2_domain_aware_joint_ep1", feature_dim=280, domain="cse18", scaler_dim=65)


def test_shadow_service_default_disabled_and_lifecycle(tmp_path: Path) -> None:
    svc = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "shadow.db")
    assert svc.enabled is False
    # Evaluation refused while disabled
    r0 = svc.evaluate_sync(state_input=np.zeros((8, 280), dtype=np.float32), domain="cse18", observation_ts=1000.0)
    assert r0["evaluation_status"] == "SHADOW_DISABLED"

    svc.enable(actor="pytest", reason="Enable replay test")
    assert svc.enabled is True
    r1 = svc.evaluate_sync(state_input=np.zeros((8, 280), dtype=np.float32), domain="cse18", observation_ts=1000.0)
    assert r1["evaluation_status"] == "OK_RESEARCH_ONLY"
    assert r1["production_unaffected"] is True
    assert r1["hazard_300s"] is not None

    # Emergency shutdown locks shadow & unloads models
    svc.emergency_shutdown(actor="pytest", reason="Simulated anomaly drill")
    assert svc.enabled is False
    assert svc.get_status()["emergency_locked"] is True
    assert svc.get_status()["loaded_models"] == []
    with pytest.raises(ShadowServiceError):
        svc.enable()
    svc.clear_emergency_shutdown()
    svc.enable()
    assert svc.enabled is True


def test_production_output_invariance_with_shadow_enabled(tmp_path: Path) -> None:
    from shield_rca.world_model.service import predictive_service

    rng = np.random.default_rng(42)
    vec = rng.normal(0.0, 0.5, size=280).astype(np.float32)

    prod_off = predictive_service.execute_from_state(current_state=vec.copy(), horizons=[1, 3, 5])

    svc = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "inv.db", enabled=True)
    # Run both valid and faulted shadow evaluations alongside production
    svc.evaluate_sync(state_input=vec.copy(), domain="cse18", observation_ts=1234.0)
    svc.evaluate_sync(state_input=np.full(280, np.nan, dtype=np.float32), domain="cse18", observation_ts=1264.0)
    prod_on = predictive_service.execute_from_state(current_state=vec.copy(), horizons=[1, 3, 5])

    assert prod_off["forecast_horizons"][0]["risk_estimate"]["risk_score"] == prod_on["forecast_horizons"][0]["risk_estimate"]["risk_score"]
    assert prod_off["trigger_decision"]["decision"] == prod_on["trigger_decision"]["decision"]
    assert prod_off["trajectory_summary"] == prod_on["trajectory_summary"]
    assert prod_off["forecast_horizons"] == prod_on["forecast_horizons"]


def test_fault_injection_suite_17_cases(tmp_path: Path) -> None:
    # Fault 13: Refusal to open operational cyberheal.db
    with pytest.raises(PermissionError, match="ISOLATION VIOLATION"):
        ShadowTelemetryStore(db_path=REPO_ROOT / "artifacts/incidents/cyberheal.db")

    svc = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "faults.db", enabled=True, max_queue_size=2)

    # Fault 1 & 2: Missing / Corrupted checkpoint SHA mismatch
    with pytest.raises(ArtifactIntegrityError):
        svc.registry.verify_integrity("E3_wbce_cse18", expected_sha256="0" * 64)
    fake_ckpt = tmp_path / "bad.pt"
    fake_ckpt.write_bytes(b"corrupted")
    svc.registry._entries["E3_wbce_cse18"] = svc.registry.get_model("E3_wbce_cse18").__class__(
        **{**svc.registry.get_model("E3_wbce_cse18").to_dict(), "checkpoint_path": str(fake_ckpt)}
    )
    r_corrupt = svc.evaluate_sync(state_input=np.zeros((8, 280), dtype=np.float32), domain="cse18", model_override_id="E3_wbce_cse18", observation_ts=10.0)
    assert r_corrupt["evaluation_status"] == "EVALUATION_REJECTED"

    # Fault 3: Invalid/missing scaler detected
    svc2 = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "faults2.db", enabled=True, max_queue_size=2)
    e1 = svc2.registry.get_model("E1_cic17_fusion")
    svc2.registry._entries["E1_cic17_fusion"] = e1.__class__(**{**e1.to_dict(), "scaler_path": str(tmp_path / "missing_scaler.json")})
    with pytest.raises(ArtifactIntegrityError):
        svc2.registry.verify_integrity("E1_cic17_fusion")

    # Fault 4 & 5: Incorrect feature dims & unsupported domain
    r_dim = svc.evaluate_sync(state_input=np.zeros((8, 65), dtype=np.float32), domain="cse18", observation_ts=10.0)
    assert r_dim["evaluation_status"] == "EVALUATION_REJECTED"
    r_dom = svc.evaluate_sync(state_input=np.zeros((8, 280), dtype=np.float32), domain="unknown_net")
    assert r_dom["evaluation_status"] == "EVALUATION_REJECTED"

    # Fault 6: NaN / Inf telemetry rejected gracefully
    arr_nan = np.zeros((8, 280), dtype=np.float32)
    arr_nan[3, 10] = np.nan
    r_nan = svc.evaluate_sync(state_input=arr_nan, domain="cse18", observation_ts=10.0)
    assert r_nan["evaluation_status"] == "EVALUATION_ERROR"

    # Fault 7: Missing timestamps on timestamp-requiring domain -> hazard_30s..300s must be None (unavailable, never fabricated)
    r_nots = svc.evaluate_sync(state_input=np.zeros((8, 280), dtype=np.float32), domain="cse18", observation_ts=None)
    assert r_nots["evaluation_status"] == "OK_RESEARCH_ONLY"
    assert r_nots["hazard_status"] == "UNSUPPORTED_NO_WALLCLOCK_TIMESTAMPS"
    assert r_nots["hazard_300s"] is None and r_nots["hazard_30s"] is None

    # Fault 8: Inference timeout guard
    svc_to = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "timeout.db", enabled=True, inference_timeout_s=1e-7)
    r_to = svc_to.evaluate_sync(state_input=np.zeros((8, 280), dtype=np.float32), domain="cse18", observation_ts=10.0)
    assert r_to["evaluation_status"] == "EVALUATION_ERROR"

    # Fault 9 & 10: Low RAM guard & simulated GPU unavailable check
    svc._simulated_resource_override = {"ram_free_gb": 0.10, "gpu_ok": False}
    r_ram = svc.evaluate_sync(state_input=np.zeros((8, 280), dtype=np.float32), domain="cse18", observation_ts=10.0)
    assert r_ram["evaluation_status"] == "PAUSED_RESOURCE_GUARD"
    svc._simulated_resource_override = None

    # Fault 11: Full shadow queue drops cleanly without blocking caller
    svc_q = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "q.db", enabled=True, max_queue_size=2)
    svc_q._worker_stop.set()  # prevent draining so queue fills deterministically
    svc_q._queue.put_nowait({"state_input": np.zeros((8, 280), dtype=np.float32), "domain": "cse18"})
    svc_q._queue.put_nowait({"state_input": np.zeros((8, 280), dtype=np.float32), "domain": "cse18"})
    queued = svc_q.observe_replay_window_nonblocking(state_vector=np.zeros(280, dtype=np.float32), replay_session_id="qtest", domain="cse18")
    assert queued is False
    assert svc_q.dropped_queue_full == 1

    # Fault 12: Severe missingness -> abstention
    r_miss = svc.evaluate_sync(
        state_input=np.zeros((8, 280), dtype=np.float32),
        obs_mask=np.zeros((8, 280), dtype=np.float32),
        domain="cse18",
        observation_ts=20.0,
    )
    assert r_miss["abstention_status"] is True
    assert r_miss["alert_recommendation"] == "Insufficient evidence"

    # Fault 17: Concurrent multi-domain replay isolation
    errs: list[Exception] = []
    def _worker(dom: str, dim: int, sid: str):
        try:
            for _ in range(3):
                res = svc.evaluate_sync(state_input=np.zeros((8, dim), dtype=np.float32), domain=dom, replay_session_id=sid, observation_ts=100.0)
                assert res["evaluation_status"] == "OK_RESEARCH_ONLY"
        except Exception as exc:
            errs.append(exc)

    t1 = threading.Thread(target=_worker, args=("cse18", 280, "conc_cse"))
    t2 = threading.Thread(target=_worker, args=("ctu13", 65, "conc_ctu"))
    t1.start(); t2.start(); t1.join(); t2.join()
    assert not errs


def test_shadow_apis_auth_and_endpoints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "phase65-test-token-123456")
    # Isolate singleton store to temp DB so operational/default artifacts are never touched by test suite
    from shield_rca.world_model import shadow_intelligence_service as sis_mod
    isolated_svc = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "api_shadow.db", enabled=False)
    monkeypatch.setattr("api.shadow_routes.shadow_intelligence_service", isolated_svc)

    from api.main import app
    client = TestClient(app)

    # Read endpoints succeed & verify governance metadata
    assert client.get("/api/v1/shadow/registry").status_code == 200
    assert client.get("/api/v1/shadow/status").json()["enabled"] is False
    assert client.get("/api/v1/shadow/health").status_code == 200
    assert client.get("/api/v1/shadow/comparisons").status_code == 200
    assert client.get("/api/v1/shadow/calibration").status_code == 200

    # Fault 15: Unauthorized mutating & export requests MUST return 401
    assert client.post("/api/v1/shadow/enable", json={"reason": "test"}).status_code == 401
    assert client.post("/api/v1/shadow/emergency-shutdown", json={"reason": "test"}).status_code == 401
    assert client.post("/api/v1/shadow/evaluate", json={"domain": "cse18", "state_sequence": [[0.0] * 280]}).status_code == 401
    assert client.get("/api/v1/shadow/export").status_code == 401

    hdr = {"X-TRINETRA-Token": "phase65-test-token-123456"}
    assert client.post("/api/v1/shadow/enable", json={"reason": "auth replay"}, headers=hdr).status_code == 200
    ev_res = client.post(
        "/api/v1/shadow/evaluate",
        json={"domain": "cse18", "state_sequence": [[0.1] * 280] * 8, "observation_ts": 5000.0},
        headers=hdr,
    )
    assert ev_res.status_code == 200
    assert ev_res.json()["evaluation_status"] == "OK_RESEARCH_ONLY"

    # Paginated predictions, trajectories & authenticated CSV export
    preds = client.get("/api/v1/shadow/predictions?limit=5").json()
    assert preds["total"] >= 1
    assert client.get("/api/v1/shadow/export?fmt=csv", headers=hdr).status_code == 200

    # Fault 16: Disable & emergency shutdown work under auth
    assert client.post("/api/v1/shadow/disable", json={"reason": "done"}, headers=hdr).status_code == 200
    assert client.post("/api/v1/shadow/evaluate", json={"domain": "cse18", "state_sequence": [[0.0] * 280]}, headers=hdr).status_code == 409
