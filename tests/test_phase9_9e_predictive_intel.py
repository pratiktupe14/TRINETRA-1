"""Focused unit, scientific-invariant, storage, safety, and API tests for TRINETRA v3.0 Phase 9.9E."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from shield_rca.v3.predictive_world_model.early_warning_engine import (
    block_bootstrap_mae_ci,
    build_attack_episodes,
    compute_state_risk_score,
    evaluate_early_warnings,
    generate_early_warnings,
)
from shield_rca.v3.predictive_world_model.integration_bridges import (
    apply_ensemble,
    build_cyberheal_forecast_advisory,
    build_predictive_digital_twin_snapshot,
    compute_model_disagreement,
    fit_val_weighted_ensemble,
    validate_incident_bridge_hard_negatives,
)
from shield_rca.v3.predictive_world_model.storage_99e import Predictive99ERepository
from shield_rca.v3.predictive_world_model.uncertainty_explainability import (
    calibrate_prediction_intervals,
    compute_attribution_stability,
    compute_calibration_metrics,
    compute_distribution_shift_psi,
    compute_state_delta_attribution,
)


def test_build_attack_episodes_and_pre_onset_context():
    labels = np.array([0] * 10 + [1, 1, 1] + [0] * 5 + [1, 1] + [0] * 2)
    eps = build_attack_episodes(labels, min_pre_context=8, session_id="s_test")
    assert len(eps) == 2
    assert eps[0]["start_idx"] == 10 and eps[0]["end_idx"] == 12 and eps[0]["duration_steps"] == 3
    assert eps[0]["has_pre_onset_context"] is True
    assert eps[1]["start_idx"] == 18 and eps[1]["end_idx"] == 19 and eps[1]["duration_steps"] == 2

    # Episode starting early lacks pre-onset context
    eps_short = build_attack_episodes(np.array([0, 0, 1, 1, 0]), min_pre_context=8, session_id="s_short")
    assert len(eps_short) == 1
    assert eps_short[0]["has_pre_onset_context"] is False


def test_generate_warnings_cooldown_dedup_and_no_remediation():
    iss = list(range(10, 25))
    scores = np.array([0.9] * len(iss))
    warns = generate_early_warnings(
        iss, scores, 0.5, forecast_horizon=10,
        model_id="WM_TEST", dataset_id="DS", session_id="S1", cooldown_steps=5,
    )
    assert [w["issued_at_step"] for w in warns] == [10, 15, 20]
    for w in warns:
        assert w["evidence_class"] == "PREDICTED"
        assert w["time_unit"] == "window_step"
        assert w["remediation_authorized"] is False
        assert w["target_step"] == w["issued_at_step"] + 10


def test_evaluate_early_warnings_episode_matching_no_tp_inflation():
    labels = np.zeros(80, dtype=np.int64)
    labels[40:55] = 1
    iss = list(range(0, 70))
    scores = np.zeros(len(iss), dtype=np.float32)
    # Emit continuous high scores before episode start (steps 20..39)
    scores[20:40] = 2.0
    res = evaluate_early_warnings(
        labels, iss, scores, 1.0,
        forecast_horizon=10, model_id="M", dataset_id="D", session_id="S",
        pre_onset_window=25, cooldown_steps=3,
    )
    em = res["episode_metrics"]
    assert em["total_episodes"] == 1
    assert em["early_warnings_matched"] == 1
    assert em["missed_events"] == 0
    assert em["lead_unit"] == "window_step"
    assert em["median_lead_steps"] == 20.0
    assert res["step_metrics"]["roc_auc"] is not None


def test_state_risk_score_and_block_bootstrap_ci():
    rng = np.random.default_rng(7)
    center = np.zeros(10, dtype=np.float32)
    states = rng.normal(0.0, 1.0, size=(120, 10)).astype(np.float32)
    mask = np.array([1] * 8 + [0, 0], dtype=np.float32)
    rs = compute_state_risk_score(states, center, valid_mask=mask)
    assert rs.shape == (120,) and np.all(np.isfinite(rs)) and np.all(rs >= 0)

    ci = block_bootstrap_mae_ci(rs, block_len=15, n_boot=50, seed=42)
    assert ci["status"] == "COMPUTED"
    assert ci["ci95_low"] <= ci["mean"] <= ci["ci95_high"]


def test_conformal_intervals_calibration_attribution_and_psi():
    rng = np.random.default_rng(123)
    val_err = np.abs(rng.normal(0.0, 1.0, size=2000))
    test_err = np.abs(rng.normal(0.0, 1.0, size=2000))
    ivs = calibrate_prediction_intervals(val_err, test_err, levels=(0.80, 0.90, 0.95))
    assert len(ivs) == 3
    for iv in ivs:
        assert abs(iv["empirical_coverage"] - iv["nominal_coverage"]) < 0.05
        assert iv["interval_full_width"] == pytest.approx(2 * iv["interval_half_width"], abs=1e-4)

    y_true = np.array([0] * 100 + [1] * 100)
    probs = np.concatenate([np.full(100, 0.1), np.full(100, 0.9)])
    cal = compute_calibration_metrics(y_true, probs)
    assert cal["status"] == "CALIBRATION_EVALUATED"
    assert cal["brier_score"] == pytest.approx(0.01, abs=1e-3)
    assert cal["ece"] == pytest.approx(0.1, abs=1e-3)

    cur = np.zeros(280, dtype=np.float32)
    fut = np.zeros(280, dtype=np.float32)
    fut[0] = 5.0
    fut[200] = -3.0
    attr = compute_state_delta_attribution(cur, fut, top_k=5)
    assert attr["causality_claimed"] is False
    assert sum(g["dims"] for g in attr["group_contributions"]) == 280
    assert sum(g["share_pct"] for g in attr["group_contributions"]) == pytest.approx(100.0, abs=0.2)

    stab = compute_attribution_stability(np.arange(1, 20, dtype=np.float32), np.arange(1, 20, dtype=np.float32))
    assert stab["spearman_rho"] == pytest.approx(1.0, abs=1e-4)

    ref = rng.normal(0.0, 1.0, size=(500, 4))
    shifted = rng.normal(3.0, 1.0, size=(500, 4))
    psi_same = compute_distribution_shift_psi(ref, ref)
    psi_diff = compute_distribution_shift_psi(ref, shifted)
    assert psi_same["shift_status"] == "STABLE"
    assert psi_diff["shift_status"] == "SIGNIFICANT_SHIFT"


def test_ensemble_digital_twin_incident_bridge_and_advisory():
    y = np.zeros((20, 4), dtype=np.float32)
    preds = {
        "good": np.full((20, 4), 0.1, dtype=np.float32),
        "bad": np.full((20, 4), 2.0, dtype=np.float32),
    }
    w = fit_val_weighted_ensemble(preds, y)
    assert w["good"] > w["bad"]
    assert sum(w.values()) == pytest.approx(1.0, abs=1e-3)
    ens = apply_ensemble(preds, w)
    assert ens.shape == (20, 4)
    dis = compute_model_disagreement(preds)
    assert dis.shape == (20,) and np.all(dis > 0)

    snap = build_predictive_digital_twin_snapshot(
        session_id="s1", issuance_step=10, horizon_steps=10,
        observed_risk=0.5, predicted_risk=1.2, uncertainty=0.3,
        disagreement=0.2, model_id="WM_TEST", attribution_summary="test delta",
    )
    assert snap["observed_timeline"]["evidence_class"] == "OBSERVED"
    assert snap["predicted_timeline"]["evidence_class"] == "PREDICTED"
    assert snap["research_only"] is True

    bridge = validate_incident_bridge_hard_negatives()
    assert bridge["predicted_class_preserved"] is True
    assert bridge["hard_negative_pred_vs_healthy"] == "CONFLICTING_EVIDENCE"
    assert bridge["legitimate_ep_vs_app"] == "CORRELATED"
    assert bridge["passed"] is True

    adv = build_cyberheal_forecast_advisory(
        {"warning_id": "wrn_1", "model_id": "M", "forecast_horizon_steps": 10, "risk_score": 1.1, "uncertainty": 0.4},
        {"human_summary": "delta summary"},
    )
    assert adv["canonical_roles_count"] == 14
    assert adv["evidence_class"] == "PREDICTED"
    assert adv["guardian_required"] is True
    assert adv["remediation_authorized"] is False
    assert adv["host_execution_enabled"] is False
    assert adv["account_mutation_enabled"] is False
    assert adv["auto_retrain_enabled"] is False


def test_storage_99e_wal_integrity_and_table_allowlist(tmp_path: Path):
    db_file = tmp_path / "test_99e.sqlite"
    repo = Predictive99ERepository(db_path=db_file)
    assert repo.integrity_check() == "ok"
    repo.save_rows(
        "pe_episodes",
        ("episode_id", "session_id", "start_idx", "end_idx", "duration_steps", "has_pre_onset_context"),
        [("ep_1", "s1", 10, 15, 6, 1)],
    )
    repo.record_audit("TEST_ACTION", "pytest", "verified write")
    counts = repo.get_counts()
    assert counts["pe_episodes"] == 1
    assert counts["pe_audit_log"] == 1
    with pytest.raises(ValueError, match="Disallowed table"):
        repo.save_rows("drop_me", ("a",), [(1,)])


def test_phase9_9e_api_routes_and_export_auth(tmp_path: Path, monkeypatch):
    manifest = tmp_path / "phase9_9e_results.json"
    manifest.write_text(json.dumps({
        "phase": "9.9E",
        "untouched_holdouts": ["CIC17_Fri_DDos"],
        "previously_evaluated": ["CIC17_Wed"],
        "val_ensemble_weights": {"WM_N4_LSTM": 0.5, "WM_N6_TRANSFORMER": 0.5},
        "ensemble_results": [],
        "early_warning_results": [{
            "dataset_id": "CIC17_Fri_DDos",
            "model_id": "WM_N6_TRANSFORMER_K10",
            "forecast_horizon_steps": 10,
            "step_metrics": {"roc_auc": 0.96, "pr_auc": 0.93, "precision": 0.88, "recall": 0.96, "f1": 0.92},
            "episode_metrics": {"total_episodes": 2, "early_warnings_matched": 1, "onset_or_late_detections": 1, "missed_events": 0, "median_lead_steps": 28.0, "lead_unit": "window_step"},
        }],
        "prediction_intervals_fri_ddos_k1": {},
        "calibration_fri_ddos_k10": {"status": "CALIBRATION_EVALUATED", "brier_score": 0.33, "ece": 0.45, "n_samples": 100, "bins": []},
        "block_bootstrap_ci_fri_ddos_k1": {},
        "state_delta_attribution_sample": {"group_contributions": [], "top_features": []},
        "attribution_seed_stability_lstm": {"spearman_rho": 0.62, "status": "COMPUTED"},
        "distribution_shift_psi": {},
        "robustness": {"clean_lstm_k1_mae": 0.51, "missing20_lstm_k1_mae": 0.62, "missing20_finite": True},
        "digital_twin_snapshot": {"twin_snapshot_id": "ptwin_1", "observed_timeline": {"evidence_class": "OBSERVED"}, "predicted_timeline": {"evidence_class": "PREDICTED"}},
        "incident_bridge_hard_negatives": {"passed": True},
        "cyberheal_advisory_sample": {"advisory_id": "chadv_1", "guardian_required": True, "remediation_authorized": False},
        "db_integrity": "ok",
        "db_counts": {"pe_warnings": 1},
        "parquet_rows": 10,
        "parquet_bytes": 1024,
        "latency_benchmarks": [],
        "total_duration_ms": 100.0,
        "peak_rss_mb": 200.0,
    }), encoding="utf-8")
    monkeypatch.setenv("TRINETRA_PWM_99E_MANIFEST", str(manifest))
    monkeypatch.setenv("TRINETRA_PWM_99E_EXPORT_DIR", str(tmp_path / "exports"))
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "test-99e-token-1234567890")

    import sys
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from configs.api.v3_predictive_world_model_routes import v3_pwm_router
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(v3_pwm_router)
    client = TestClient(app)

    r_sum = client.get("/api/v3/predictive-world-model/phase9-9e/summary")
    assert r_sum.status_code == 200
    assert r_sum.json()["safety_flags"]["remediation_authorized"] is False

    r_ew = client.get("/api/v3/predictive-world-model/phase9-9e/early-warnings")
    assert r_ew.status_code == 200
    assert r_ew.json()["lead_unit"] == "window_step"
    assert len(r_ew.json()["items"]) == 1

    assert client.get("/api/v3/predictive-world-model/phase9-9e/uncertainty").status_code == 200
    assert client.get("/api/v3/predictive-world-model/phase9-9e/attribution").status_code == 200
    assert client.get("/api/v3/predictive-world-model/phase9-9e/digital-twin").status_code == 200
    assert client.get("/api/v3/predictive-world-model/phase9-9e/advisories").status_code == 200

    # Export requires operator token
    assert client.get("/api/v3/predictive-world-model/phase9-9e/export/csv").status_code == 401
    # Invalid format rejected with auth
    assert client.get("/api/v3/predictive-world-model/phase9-9e/export/exe", headers={"X-TRINETRA-Token": "test-99e-token-1234567890"}).status_code == 400
    # Valid CSV export succeeds
    r_exp = client.get("/api/v3/predictive-world-model/phase9-9e/export/csv", headers={"X-TRINETRA-Token": "test-99e-token-1234567890"})
    assert r_exp.status_code == 200
    assert "WM_N6_TRANSFORMER_K10" in r_exp.text
