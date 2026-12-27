"""TRINETRA Phase 6.6.2 Corrective Intelligence, Preprocessing Parity, Flow Stability & OOD Tests."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "configs") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "configs"))

from shield_rca.forecasting_research.memmap_streaming import ResearchFeaturePreprocessorV2  # noqa: E402
from shield_rca.network_state.state_schema import STATE_FEATURE_NAMES  # noqa: E402
from shield_rca.streaming.realtime_flow_aggregator import RealtimeFlowAggregator  # noqa: E402
from shield_rca.streaming.temporal_window_engine import TemporalWindowEngine  # noqa: E402
from shield_rca.telemetry.flow_features import MIN_STABLE_FLOW_DURATION_US, extract_flow_features  # noqa: E402
from shield_rca.telemetry.pcap_parser import RawPacketRecord  # noqa: E402
from shield_rca.world_model.inference_preprocessor import (  # noqa: E402
    CandidateInferencePreprocessor,
    DoubleTransformationError,
    FeatureOrderError,
    build_model_preprocessing_compatibility_matrix,
)
from shield_rca.world_model.research_registry import ArtifactIntegrityError, ResearchModelRegistry  # noqa: E402
from shield_rca.world_model.service import predictive_service  # noqa: E402
from shield_rca.world_model.shadow_intelligence_service import ShadowIntelligenceService  # noqa: E402
from shield_rca.world_model.statistical_baseline import IndependentStatisticalMonitor  # noqa: E402


def test_training_to_inference_preprocessing_parity() -> None:
    """Runtime CandidateInferencePreprocessor must match training ResearchFeaturePreprocessorV2 identically."""
    reg = ResearchModelRegistry(REPO_ROOT)
    rng = np.random.default_rng(2026)

    for model_id, scaler_rel, dim in (
        ("E1_cic17_fusion", "artifacts/world_model/candidates/candidate_d/D1_cicids2017/preprocessor_v2.json", 280),
        ("E2_domain_aware_joint_ep1", "artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/preprocessor_v2.json", 280),
        ("E3_wbce_ctu13", "artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/preprocessor_v2.json", 65),
    ):
        train_prep = ResearchFeaturePreprocessorV2.load(REPO_ROOT / scaler_rel)
        inf_prep = CandidateInferencePreprocessor.from_registry(model_id, reg)

        x_raw = rng.normal(0.0, 25.0, size=(12, dim)).astype(np.float32)

        # 1. Exact algebraic parity with ResearchFeaturePreprocessorV2.transform(...)
        z_train = train_prep.transform(x_raw)
        res_inf_exact = inf_prep.transform(x_raw, input_stage="raw_state", enforce_constant_mask=False)
        assert np.allclose(z_train, res_inf_exact.transformed, atol=1e-6), f"Parity mismatch on {model_id}"

        # 2. Constant-mask enforcement zeroes untrained constant columns on noisy live inputs
        x_const_noise = x_raw.copy()
        if np.any(train_prep.constant_mask_):
            x_const_noise[:, train_prep.constant_mask_] = 999.0
            res_masked = inf_prep.transform(x_const_noise, input_stage="raw_state")
            assert np.allclose(res_masked.transformed[:, train_prep.constant_mask_], 0.0)


def test_preprocessor_guards_missing_order_double_transform_and_no_refit(tmp_path: Path) -> None:
    reg = ResearchModelRegistry(REPO_ROOT)
    inf_prep = CandidateInferencePreprocessor.from_registry("E1_cic17_fusion", reg)

    # Double transformation guard
    with pytest.raises(DoubleTransformationError):
        inf_prep.transform(np.zeros((2, 280), dtype=np.float32), input_stage="symlog_z")

    # Feature order guard
    reversed_names = list(reversed(STATE_FEATURE_NAMES))
    with pytest.raises(FeatureOrderError):
        inf_prep.transform(np.zeros((2, 280), dtype=np.float32), feature_names=reversed_names)

    # Read-only refit lock
    with pytest.raises(PermissionError):
        inf_prep.fit(np.zeros((4, 280), dtype=np.float32))

    # Missing scaler abstains/rejects inside ShadowIntelligenceService rather than passing raw states
    svc = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "missing_sc.db", enabled=True)
    e1 = svc.registry.get_model("E1_cic17_fusion")
    svc.registry._entries["E1_cic17_fusion"] = e1.__class__(
        **{**e1.to_dict(), "scaler_path": str(tmp_path / "nonexistent_prep.json")}
    )
    out = svc.evaluate_sync(state_input=np.zeros((8, 280), dtype=np.float32), domain="cic17")
    assert out["evaluation_status"] == "EVALUATION_REJECTED"
    assert out["abstention_status"] is True

    # Compatibility matrix covers all 26 registered models (18 baseline + 8 Candidate G)
    mat = build_model_preprocessing_compatibility_matrix(reg)
    assert len(mat) == 26


def test_zero_duration_and_extreme_flow_rate_stabilization() -> None:
    """Zero/sub-microsecond flows must yield bounded physical experimental rates without touching production canonical_vector."""
    agg = RealtimeFlowAggregator(idle_timeout_s=1.0)
    # Single-packet IPv6 flow -> zero elapsed duration (t_end == t_start)
    p1 = RawPacketRecord(
        timestamp=1700000000.0,
        src_ip="2409:40c2:641a:eb31::1",
        dst_ip="64:ff9b::67e7:63cf",
        src_port=51234,
        dst_port=443,
        protocol=6,
        ip_length=1360,
        payload_length=1300,
        tcp_flags=0x10,
        ip_version=6,
    )
    agg.process_packet(p1)
    flows = agg.flush_all()
    assert len(flows) == 1
    fl = flows[0]

    assert fl.rate_stabilized is True
    assert fl.experimental_vector is not None
    assert np.all(np.isfinite(fl.experimental_vector))
    assert np.all(np.isfinite(fl.canonical_vector))
    # Stabilized bytes/s respects 1 us floor: 1360 / 1e-6 = 1.36e9 (not 1.36e18!)
    assert fl.features_dict["flow_bytes_per_s_stabilized"] == pytest.approx(1360.0 / (MIN_STABLE_FLOW_DURATION_US / 1e6), rel=1e-4)
    assert fl.features_dict["flow_duration_us_stabilized"] == pytest.approx(MIN_STABLE_FLOW_DURATION_US)

    # Also validate TemporalWindowEngine preserves separate state_vector vs experimental_state_vector
    twe = TemporalWindowEngine(window_size=4, stride=1, deduplicate=False)
    for i in range(4):
        agg2 = RealtimeFlowAggregator(idle_timeout_s=1.0)
        agg2.process_packet(RawPacketRecord(1700000000.0 + i, p1.src_ip, p1.dst_ip, 50000 + i, 443, 6, 1360, 1300, 0x10, 6))
        f_i = agg2.flush_all()[0]
        ns = twe.add_flow(f_i)
    assert ns is not None
    assert ns.experimental_state_vector is not None
    assert float(np.linalg.norm(ns.experimental_state_vector)) < float(np.linalg.norm(ns.state_vector))
    assert ns.flow_metadata["ipv6_fraction"] == 1.0
    assert ns.flow_metadata["nat64_fraction"] == 1.0


def test_independent_statistical_baseline_and_ipv6_ood_abstention(tmp_path: Path) -> None:
    """Independent MAD+EWMA monitor must decouple from curr_prob, and extreme OOD IPv6 traffic must abstain."""
    mon = IndependentStatisticalMonitor(ewma_alpha=0.15)
    z_calm = np.zeros((3, 280), dtype=np.float32)
    mask = np.ones((3, 280), dtype=np.float32)
    res_calm = mon.score_batch(z_curr=z_calm, effective_mask=mask, session_id="s_calm")
    assert all(r.statistical_anomaly_score < 0.30 for r in res_calm)
    assert all(r.is_calibrated_probability is False for r in res_calm)

    # Extreme shifted z-scores produce higher statistical anomaly score cleanly
    z_anom = np.full((1, 280), 6.5, dtype=np.float32)
    res_anom = mon.score_batch(z_curr=z_anom, effective_mask=mask[:1], session_id="s_calm")
    assert res_anom[0].statistical_anomaly_score > res_calm[0].statistical_anomaly_score

    # ShadowIntelligenceService in live_280d with extreme OOD vector -> abstains cleanly, never High-risk warning
    svc = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "ood.db", enabled=True)
    extreme_vec = np.full(280, 1e15, dtype=np.float32)
    r_ood = svc.evaluate_sync(
        state_input=extreme_vec,
        domain="live_280d",
        replay_session_id="MON-OOD",
        observation_ts=1700000000.0,
        live_metadata={"ipv6_fraction": 0.85, "nat64_fraction": 0.50, "udp_fraction": 0.40},
    )
    assert r_ood["evaluation_status"] == "OK_RESEARCH_ONLY"
    assert r_ood["explanation"]["ood_detected"] is True
    assert r_ood["abstention_status"] is True
    assert r_ood["alert_recommendation"] == "Insufficient evidence"
    assert r_ood["hazard_30s"] is None and r_ood["hazard_300s"] is None
    assert r_ood["explanation"]["statistical_baseline"]["statistical_anomaly_score"] != r_ood["current_attack_prob"]


def test_microbatch_queue_overload_and_production_isolation(tmp_path: Path) -> None:
    """Bounded micro-batched worker drains rapid replay bursts without blocking caller or mutating Production."""
    vec = np.random.default_rng(99).normal(0.0, 1.0, size=280).astype(np.float32)
    prod_before = predictive_service.execute_from_state(current_state=vec.copy(), horizons=[1, 3, 5])

    svc = ShadowIntelligenceService(
        repo_root=REPO_ROOT,
        db_path=tmp_path / "mb.db",
        enabled=True,
        max_queue_size=64,
        microbatch_size=32,
    )
    queued = 0
    for i in range(48):
        if svc.observe_replay_window_nonblocking(
            state_vector=vec,
            replay_session_id="MB-BURST",
            domain="live_280d",
            observation_ts=1700000000.0 + i,
        ):
            queued += 1
        if (i + 1) % 16 == 0:
            time.sleep(0.02)

    svc._queue.join()
    st = svc.get_status()
    assert queued >= 45
    assert st["completed_predictions"] == queued
    assert st["error_count"] == 0
    svc.disable()

    prod_after = predictive_service.execute_from_state(current_state=vec.copy(), horizons=[1, 3, 5])
    assert prod_before["forecast_horizons"] == prod_after["forecast_horizons"]
    assert prod_before["trigger_decision"] == prod_after["trigger_decision"]


def test_phase6_6_2_api_guardian_and_compatibility_endpoints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "phase662-guardian-token-888")
    iso_svc = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "api662.db", enabled=False)
    monkeypatch.setattr("api.shadow_routes.shadow_intelligence_service", iso_svc)

    from api.main import app
    client = TestClient(app)

    reg = client.get("/api/v1/shadow/registry").json()
    assert "preprocessing_contracts" in reg and len(reg["preprocessing_contracts"]) == 26
    assert reg["promoted_candidates_count"] == 0

    hlth = client.get("/api/v1/shadow/health").json()
    assert hlth["safe_mode_enforced"] is True
    assert "coverage_pct" in hlth["worker_health"]

    assert client.post("/api/v1/shadow/enable", json={"reason": "noauth"}).status_code == 401
    assert client.post("/api/v1/monitor/live/authorize", json={"interface": "Wi-Fi"}).status_code == 401
