"""Focused automated tests for TRINETRA v3.0 Phase 9.9B & 9.9C + Phase 9.8 correlation fix."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.incident_intelligence.correlation_engine import correlate_events
from shield_rca.v3.incident_intelligence.evidence_contracts import normalize_event
from shield_rca.v3.predictive_world_model.feature_audit import audit_feature_matrix, build_280d_contract_rows
from shield_rca.v3.predictive_world_model.forecasting import (
    check_seasonal_support,
    compute_forecast_metrics,
    estimate_phase9_9d_neural_configs,
    fit_eval_ridge_forecast,
    forecast_baselines_horizon,
)
from shield_rca.v3.predictive_world_model.temporal_engine import (
    apply_frozen_scaler,
    build_lazy_window_indices,
    detect_temporal_leakage,
    fit_train_only_scaler,
)


def test_phase9_8_correlation_fix_blocks_derived_and_predicted_healthy():
    t0 = 1766900000.0
    auth = normalize_event({"source_domain": "IDENTITY", "source_event_id": "a1", "observed_at": t0, "entities": ["h1"], "evidence_class": "OBSERVED", "severity": "MEDIUM", "confidence": 0.8})
    det = normalize_event({"source_domain": "DETECTION", "source_event_id": "d1", "observed_at": t0 + 30, "entities": ["h1"], "evidence_class": "DERIVED", "severity": "MEDIUM", "confidence": 0.8})
    ai = normalize_event({"source_domain": "AI_ANOMALY", "source_event_id": "ai1", "observed_at": t0 + 40, "entities": ["h1"], "evidence_class": "PREDICTED", "severity": "MEDIUM", "confidence": 0.7})
    sys_ok = normalize_event({"source_domain": "SYSTEM_HEALTH", "source_event_id": "s1", "observed_at": t0 + 45, "entities": ["h1"], "evidence_class": "OBSERVED", "severity": "LOW", "confidence": 0.8, "attributes": {"status": "HEALTHY"}})
    corrs = correlate_events([auth, det, ai, sys_ok], window_key="5m")
    by_pair = {frozenset((c["evidence_a_id"], c["evidence_b_id"])): c["outcome"] for c in corrs}
    assert by_pair[frozenset((auth.evidence_id, det.evidence_id))] == "POSSIBLY_RELATED"
    assert by_pair[frozenset((ai.evidence_id, sys_ok.evidence_id))] == "CONFLICTING_EVIDENCE"


def test_280d_contract_and_feature_quality_audit():
    rows = build_280d_contract_rows()
    assert len(rows) == 280 and rows[0]["index"] == 0 and rows[-1]["index"] == 279
    X = np.ones((20, 4), dtype=np.float32)
    X[:, 0] = np.linspace(0, 1, 20)
    fq = audit_feature_matrix(X)
    assert fq["constant_dims_count"] == 3 and fq["usable_non_constant_dims"] == 1


def test_lazy_windows_respect_session_boundaries():
    sessions = [{"session_id": "s1", "start_row": 0, "end_row": 15}, {"session_id": "s2", "start_row": 15, "end_row": 35}]
    idx = build_lazy_window_indices(sessions, context_len=8, horizon=3)
    assert all(not (e < 15 and t >= 15) for _, e, t in idx)
    assert len(idx) == (15 - 8 - 3 + 1) + (20 - 8 - 3 + 1)


def test_leakage_detector_rejects_negative_fixtures():
    assert detect_temporal_leakage([1, 2], [5, 6], [10, 11], train_input_max=1, val_input_min=4, val_input_max=5, test_input_min=9)["leakage_clean"] is True
    assert detect_temporal_leakage([1, 2], [2, 3], [5, 6], train_input_max=1, val_input_min=3, val_input_max=3, test_input_min=5)["leakage_clean"] is False
    assert detect_temporal_leakage([1, 2], [5, 6], [10, 11], train_input_max=1, val_input_min=4, val_input_max=5, test_input_min=9, scaler_fit_partition="all")["leakage_clean"] is False
    assert detect_temporal_leakage([1, 2], [5, 6], [10, 11], train_input_max=1, val_input_min=4, val_input_max=5, test_input_min=9, threshold_tuned_on="test")["leakage_clean"] is False
    assert detect_temporal_leakage([1, 2], [5, 6], [10, 11], train_input_max=1, val_input_min=4, val_input_max=5, test_input_min=9, cross_session_windows=1)["leakage_clean"] is False


def test_forecasting_metrics_mase_and_baselines():
    rng = np.random.default_rng(7)
    X_tr = rng.normal(0, 1, (80, 6)).astype(np.float32)
    X_va = rng.normal(0, 1, (30, 6)).astype(np.float32)
    X_te = rng.normal(0, 1, (30, 6)).astype(np.float32)
    sc, meta = fit_train_only_scaler(X_tr)
    assert meta["fit_partition"] == "train_only"
    X_tr_s, X_va_s, X_te_s = apply_frozen_scaler(sc, X_tr), apply_frozen_scaler(sc, X_va), apply_frozen_scaler(sc, X_te)
    preds = forecast_baselines_horizon(X_tr_s, X_te_s, horizon=3)
    m = compute_forecast_metrics(preds["y_true"], preds["B2_RollingMean"], preds["B0_Persistence"], train_naive_mae=1.5)
    assert m["mase"] is not None and m["mase"] != m["relative_mae"]
    assert check_seasonal_support(X_tr_s, candidate_period=12)["supported"] is False
    rf = fit_eval_ridge_forecast(X_tr_s, X_va_s, X_te_s, horizon=1, residual=True)
    assert rf["pred_test"].shape == rf["y_test"].shape
    assert len(estimate_phase9_9d_neural_configs(280, 16, 16)) == 6


def test_pwm_api_lock_and_read_only(monkeypatch: pytest.MonkeyPatch):
    token = "test-pwm-tok-99"
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", token)
    from api.main import app
    client = TestClient(app)
    r = client.get("/api/v3/predictive-world-model/overview")
    assert r.status_code == 200 and r.json()["gpu_training_activated"] is False
    assert len(client.get("/api/v3/predictive-world-model/feature-contract").json()["items"]) == 280
    assert client.post("/api/v3/predictive-world-model/training/lock").status_code == 401
    assert client.post("/api/v3/predictive-world-model/training/lock", headers={"X-TRINETRA-Token": token}).status_code == 409
