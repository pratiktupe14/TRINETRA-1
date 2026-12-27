"""TRINETRA Phase 4.1 — Comprehensive Scientific, Optimization, Shadow & Governance Test Suite."""

from __future__ import annotations

import hashlib
from pathlib import Path
from unittest.mock import patch

import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient

import api.main as api_main
from shield_rca.network_state.state_encoder import NetworkStateEncoder
from shield_rca.network_state.state_schema import STATE_FEATURE_DIM, STATE_FEATURE_NAMES
from shield_rca.streaming.live_monitoring_service import LiveMonitoringService
from shield_rca.world_model.registry import (
    ModelLifecycleStatus,
    ModelRegistry,
    RegisteredModelEntry,
    compute_sha256,
    evaluate_promotion_gates,
)
from shield_rca.world_model.service import PredictiveService
from shield_rca.world_model.shadow_wrapper import (
    OptimizedShadowWorldModelWrapper,
    ShadowConfig,
    ShadowWorldModelWrapper,
)

FROZEN_HASHES = {
    "artifacts/world_model/best_model.pt": "78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4",
    "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt": "77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592",
    "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib": "91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e",
}


def test_frozen_checkpoints_bit_identical() -> None:
    for rel, expected in FROZEN_HASHES.items():
        p = Path(rel)
        assert p.exists(), f"Missing frozen artifact: {rel}"
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        assert actual == expected, f"Hash mismatch for {rel}: {actual} != {expected}"


def test_280d_schema_ordering_and_f275_f276_caps() -> None:
    assert STATE_FEATURE_DIM == 280
    assert len(STATE_FEATURE_NAMES) == 280
    assert STATE_FEATURE_NAMES[275] == "macro_down_up_ratio"
    assert STATE_FEATURE_NAMES[276] == "macro_syn_ack_ratio"

    enc = NetworkStateEncoder()
    w = np.ones((10, 78), dtype=np.float32) * 1e6
    ns = enc.encode_window(w)
    assert ns.state_vector.shape == (280,)
    assert np.all(np.isfinite(ns.state_vector))
    assert float(ns.state_vector[275]) <= 1000.0
    assert float(ns.state_vector[276]) <= 100.0


def test_scaler_and_batched_vs_single_inference_equivalence() -> None:
    scaler = joblib.load(
        "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib"
    )
    assert getattr(scaler, "n_features_in_", 280) == 280

    rng = np.random.RandomState(123)
    s = rng.uniform(0.1, 20.0, size=(280,)).astype(np.float32)
    z = scaler.transform(s.reshape(1, -1))
    assert z.shape == (1, 280)
    assert np.all(np.isfinite(z))

    svc = PredictiveService()
    inf = svc._ensure_model_loaded()
    batched = inf.predict_horizons(s, [1, 3, 5], delta_t=1.0)
    for k in (1, 3, 5):
        single = inf.predict(s, horizon=k, delta_t=float(k))
        diff = float(np.max(np.abs(batched[k]["predicted_state"] - single["predicted_state"])))
        assert diff < 1e-5, f"Horizon k={k} batched vs single mismatch: {diff}"

    # Verify non-finite input guard raises explicit ValueError
    s_nan = s.copy()
    s_nan[5] = np.nan
    with pytest.raises(ValueError):
        inf.predict(s_nan, horizon=1)
    with pytest.raises(ValueError):
        inf.predict_horizons(s_nan, [1, 3])


def test_live_monitoring_shadow_disabled_by_default_and_async_isolation(tmp_path: Path) -> None:
    mon = LiveMonitoringService()
    assert mon.shadow_wrapper is None
    st = mon.get_shadow_status()
    assert st["enabled"] is False
    assert st["initialized"] is False

    svc = PredictiveService()
    wrapper = OptimizedShadowWorldModelWrapper(
        primary_service=svc,
        config=ShadowConfig(
            enabled=True,
            async_mode=True,
            max_queue_size=64,
            shadow_log_path=tmp_path / "shadow.jsonl",
            track_future_alignment=True,
        ),
        buffer_flush_size=10,
    )
    rng = np.random.RandomState(7)
    states = rng.uniform(0.5, 5.0, size=(8, 280)).astype(np.float32)
    for idx in range(8):
        direct = svc.execute_from_state(states[idx], horizons=[1, 3, 5])
        wrapped = wrapper.execute_from_state(states[idx], horizons=[1, 3, 5])
        assert wrapped["trigger_decision"] == direct["trigger_decision"]
        assert wrapped["trajectory_summary"] == direct["trajectory_summary"]

    wrapper.flush_and_wait(timeout=3.0)
    tel = wrapper.get_shadow_telemetry()
    assert tel["stats"]["total_shadow_executions"] == 8
    assert tel["stats"]["aligned_comparisons"] >= 1
    wrapper.shutdown()


def test_shadow_queue_backpressure_and_failure_shielding(tmp_path: Path) -> None:
    svc = PredictiveService()
    wrapper = ShadowWorldModelWrapper(
        primary_service=svc,
        config=ShadowConfig(
            enabled=True,
            async_mode=True,
            max_queue_size=1,
            shadow_log_path=tmp_path / "bp.jsonl",
        ),
    )
    s = np.ones((280,), dtype=np.float32)
    with patch.object(wrapper, "_run_shadow_inference", side_effect=RuntimeError("Injected candidate error")):
        res = wrapper.execute_from_state(s, horizons=[1, 3, 5])
        assert res["status"] == "SUCCESS"
        wrapper.flush_and_wait(timeout=1.0)
    wrapper.shutdown()
    tel = wrapper.get_shadow_telemetry()
    assert tel["stats"]["total_shadow_errors"] >= 1


def test_model_registry_promotion_gates_and_sandbox_rollback(tmp_path: Path) -> None:
    gate_fail = evaluate_promotion_gates({
        "z_mae_improvement_vs_prod_pct": 19.85,
        "max_p_holm": 0.015,
        "protocol_c_botnet_roc_auc": 0.5604,
        "protocol_c_infiltration_roc_auc": 0.7951,
        "protocol_c_botnet_precision": 0.1517,
        "protocol_c_infiltration_precision": 0.0412,
        "protocol_c_botnet_fpr": 0.0142,
        "regression_zero_failures": True,
        "safe_mode_enforced": True,
    })
    assert gate_fail["eligible_for_promotion"] is False
    assert "B:" in gate_fail["recommendation"]
    assert "detection_roc_auc" in gate_fail["failed_gates"]
    assert "detection_precision" in gate_fail["failed_gates"]
    assert "botnet_fpr" in gate_fail["failed_gates"]

    reg = ModelRegistry(active_production_dir="artifacts/world_model")
    ckpt = Path("artifacts/world_model/best_model.pt")
    reg.register(RegisteredModelEntry(
        model_id="prod",
        display_name="Prod",
        architecture="StateResidualDynamicsModel",
        status=ModelLifecycleStatus.ACTIVE_PRODUCTION,
        checkpoint_path=str(ckpt),
        checkpoint_sha256=compute_sha256(ckpt),
        scaler_path=None,
        scaler_sha256=None,
        normalization_domain="raw",
        state_dim=280,
        training_dataset="cic",
    ))

    # Production directory overwrite must be refused
    with pytest.raises(PermissionError):
        reg.stage_rollback("prod", "artifacts/world_model", dry_run=False)

    # Isolated sandbox rollback must succeed without mutating live prod hash
    before = compute_sha256(ckpt)
    rec = reg.stage_rollback("prod", tmp_path / "sandbox", dry_run=False)
    after = compute_sha256(ckpt)
    assert rec["verified_sha256"] == before == after
    assert (tmp_path / "sandbox" / "best_model.pt").exists()


def test_phase4_1_extended_dashboard_apis() -> None:
    client = TestClient(api_main.app)

    r_wm = client.get("/api/v1/dashboard/world-model")
    assert r_wm.status_code == 200
    d_wm = r_wm.json()
    assert d_wm["state_schema"]["dimension"] == 280
    assert "phase4_1" in d_wm
    assert len(d_wm["phase4_1"]["model_comparison"]) >= 7
    assert "shadow_telemetry" in d_wm

    r_sh = client.get("/api/v1/dashboard/world-model/shadow")
    assert r_sh.status_code == 200
    d_sh = r_sh.json()
    assert d_sh["live_shadow"]["enabled"] is False
    assert "NOT PROMOTED" in d_sh["live_shadow"]["promotion_status"]

    r_an = client.get("/api/v1/dashboard/analytics")
    assert r_an.status_code == 200
    d_an = r_an.json()
    assert "provenance_metadata" in d_an
    assert len(d_an["phase41_model_comparison"]) >= 7

    r_hl = client.get("/api/v1/dashboard/system-health")
    assert r_hl.status_code == 200
    d_hl = r_hl.json()
    assert d_hl["safe_mode"] is True
    assert "inference_performance" in d_hl
    assert "shadow_queue_health" in d_hl
