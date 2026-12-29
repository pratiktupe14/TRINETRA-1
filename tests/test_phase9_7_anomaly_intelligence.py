"""Focused tests for TRINETRA v3.0 Phase 9.7 & Phase 9.6 9-col dedup reconciliation."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.anomaly_intelligence.classical_models import (
    fit_score_m1_isolation_forest,
    fit_score_m2_lof,
    fit_score_m3_ocsvm,
    fit_score_m4_pca,
    score_b0_persistence,
    score_b1_median_mad,
    score_b2_ewma,
    score_b3_percentile,
    score_b4_seasonal,
)
from shield_rca.v3.anomaly_intelligence.evaluation_governance import (
    build_ai_advisory,
    calibrate_threshold_percentile,
    compute_psi,
    ensemble_normalize_and_average,
    evaluate_anomaly_scores,
    explain_reconstruction_error,
)
from shield_rca.v3.anomaly_intelligence.features_splits import (
    audit_leakage,
    chronological_purged_split,
    fit_transform_train_only,
)
from shield_rca.v3.anomaly_intelligence.neural_models import build_neural_architecture, get_neural_catalog
from shield_rca.v3.identity_intelligence.authentication_events import stream_lanl_auth


def test_phase9_6_lanl_9col_dedup_preserves_distinct_same_second():
    ds = Path(r"D:\TRINETRA\dataset")
    if not (ds / "02_identity_security/lanl/authentication/auth.txt.gz").exists():
        pytest.skip("LANL auth dataset absent")
    res = stream_lanl_auth(ds, max_lines=5000)
    assert res["stats"]["duplicates_ignored"] == 0
    assert res["stats"]["accepted"] == 5000


def test_chronological_purged_split_and_leakage_audit():
    rng = np.random.default_rng(7)
    X = rng.normal(size=(100, 6)).astype(np.float32)
    sp = chronological_purged_split(100, purge_gap=2)
    assert max(sp["train_idx"]) + 2 < min(sp["val_idx"])
    assert max(sp["val_idx"]) + 2 < min(sp["test_idx"])
    lk = audit_leakage(X[sp["train_idx"]], X[sp["val_idx"]], X[sp["test_idx"]], train_idx=sp["train_idx"], val_idx=sp["val_idx"], test_idx=sp["test_idx"])
    assert lk["leakage_clean"] is True
    tr, va, te, _ = fit_transform_train_only(X[sp["train_idx"]], X[sp["val_idx"]], X[sp["test_idx"]])
    assert np.isfinite(tr).all() and np.isfinite(va).all() and np.isfinite(te).all()


def test_baselines_classical_models_and_ensemble():
    rng = np.random.default_rng(11)
    X_tr = rng.normal(0.0, 1.0, size=(80, 6)).astype(np.float32)
    X_va = rng.normal(0.0, 1.0, size=(20, 6)).astype(np.float32)
    X_te = rng.normal(0.0, 1.0, size=(20, 6)).astype(np.float32)
    X_te[-2:] += 6.0
    y_te = np.zeros(20, dtype=int)
    y_te[-2:] = 1

    assert len(score_b0_persistence(X_te)) == 20
    assert len(score_b1_median_mad(X_tr, X_te)) == 20
    assert len(score_b2_ewma(X_te)) == 20
    assert len(score_b3_percentile(X_tr, X_te)) == 20
    assert len(score_b4_seasonal(X_tr, X_te)) == 20

    m1 = fit_score_m1_isolation_forest(X_tr, X_va, X_te)
    m2 = fit_score_m2_lof(X_tr, X_va, X_te, max_train=80)
    m3 = fit_score_m3_ocsvm(X_tr, X_va, X_te, max_train=80)
    m4 = fit_score_m4_pca(X_tr, X_va, X_te)
    thr = calibrate_threshold_percentile(m1["val_scores"], percentile=95.0)
    ev = evaluate_anomaly_scores(y_te, m1["test_scores"], thr)
    assert ev["ground_truth_status"] == "LABELLED_EVALUATED"
    assert evaluate_anomaly_scores(np.zeros(20, dtype=int), m1["test_scores"], thr)["ground_truth_status"] == "INSUFFICIENT_GROUND_TRUTH"

    ens = ensemble_normalize_and_average({"m1": m1["test_scores"], "m4": m4["test_scores"]})
    assert len(ens) == 20 and np.isfinite(ens).all()

    xai = explain_reconstruction_error([f"f{i}" for i in range(6)], X_te[-1], m4["test_feature_errors"][-1], model_id="M4")
    assert xai["causality_claimed"] is False and len(xai["top_contributions"]) == 5
    adv = build_ai_advisory(model_id="M4", domain="NETWORK", score=5.0, threshold=1.0, explanation=xai)
    assert adv["guardian_required"] is True and adv["remediation_authorized"] is False and adv["production_model_modified"] is False

    psi = compute_psi(X_tr[:, 0], X_te[:, 0] + 4.0)
    assert psi["shift_status"] in {"MODERATE_SHIFT", "SIGNIFICANT_SHIFT"}


def test_neural_architectures_cpu_forward_only():
    import torch
    for spec in get_neural_catalog():
        mod = build_neural_architecture(spec["model_id"], input_dim=6)
        x = torch.randn(2, 4, 6) if spec["input_type"] == "ORDERED_SEQUENCE" else torch.randn(4, 6)
        with torch.no_grad():
            out = mod(x)
            y = out[0] if isinstance(out, tuple) else out
            assert y.shape == x.shape and torch.isfinite(y).all().item()


def test_anomaly_api_auth_and_shadow_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    token = "test-aii-token-97"
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", token)
    monkeypatch.setenv("TRINETRA_RESEARCH_V3_ROOT", str(tmp_path / "res97"))
    monkeypatch.setenv("TRINETRA_ANOMALY_V3_DB_PATH", str(tmp_path / "res97" / "ai.sqlite"))

    from api.main import app

    client = TestClient(app)
    r_ov = client.get("/api/v3/anomaly-intelligence/overview")
    assert r_ov.status_code == 200
    assert r_ov.json()["production_promotion_enabled"] is False
    assert r_ov.json()["shadow_default_state"] == "SHADOW_RESEARCH_DISABLED"
    assert client.get("/api/v3/anomaly-intelligence/shadow-events").status_code == 401
    assert client.post("/api/v3/anomaly-intelligence/training/request").status_code == 401

    headers = {"X-TRINETRA-Token": token}
    assert client.get("/api/v3/anomaly-intelligence/shadow-events", headers=headers).status_code == 200
