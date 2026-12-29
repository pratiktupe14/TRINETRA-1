"""Focused unit & integration tests for TRINETRA v3.0 Phase 9.9D Neural World Models."""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.predictive_world_model.neural_world_models import (
    ALL_WM_ARCHS,
    WMTrainConfig,
    build_multi_horizon_arrays,
    predict_wm_checkpoint,
    train_wm_model,
    verify_fresh_reload_wm,
    verify_future_perturbation_causality,
)


def _synth(n: int = 72, d: int = 12, seed: int = 5) -> np.ndarray:
    return np.random.default_rng(seed).normal(0, 1, (n, d)).astype(np.float32)


def test_multi_horizon_alignment_strictly_future():
    X = np.arange(60, dtype=np.float32).reshape(30, 2)
    tx, ty, last = build_multi_horizon_arrays(X, context_len=5, horizons=(1, 3, 5, 10))
    assert tx.shape == (16, 5, 2) and ty.shape == (16, 4, 2)
    assert np.array_equal(last[0], X[4])
    assert np.array_equal(ty[0, 0], X[5]) and np.array_equal(ty[0, 3], X[14])


@pytest.mark.parametrize("arch", ALL_WM_ARCHS)
def test_all_six_wm_architectures_train_and_update(tmp_path: Path, arch: str):
    X_tr, X_va = _synth(60, 12, 1), _synth(40, 12, 2)
    mask = np.ones(12, dtype=np.float32); mask[-2:] = 0.0
    cfg = WMTrainConfig(arch=arch, input_dim=12, hidden_dim=16, context_len=6, batch_size=16, max_epochs=2, loss_type="huber", seed=42)
    res = train_wm_model(cfg, X_tr, X_va, output_dir=tmp_path, valid_mask=mask)
    assert res["status"] == "COMPLETED" and res["epochs_completed"] == 2
    assert res["param_changed"] is True and res["param_delta_l2"] > 0.0
    assert Path(res["checkpoint_path"]).exists() and len(res["checkpoint_sha256"]) == 64
    preds, tgt, _ = predict_wm_checkpoint(Path(res["checkpoint_path"]), X_va)
    assert preds.shape == tgt.shape and np.isfinite(preds).all()


def test_causal_perturbation_tcn_and_transformer():
    assert verify_future_perturbation_causality("WM_N5_CAUSAL_TCN", 12, 10)["causal_verified"] is True
    assert verify_future_perturbation_causality("WM_N6_COMPACT_TRANSFORMER", 12, 10)["causal_verified"] is True


def test_wm_fresh_reload_and_cancel_resume(tmp_path: Path):
    X_tr, X_va = _synth(48, 8, 3), _synth(32, 8, 4)
    cfg = WMTrainConfig(arch="WM_N1_RESIDUAL_MLP", input_dim=8, hidden_dim=16, context_len=5, max_epochs=3, patience=10)
    res = train_wm_model(cfg, X_tr, X_va, output_dir=tmp_path / "m")
    rc = verify_fresh_reload_wm(Path(res["checkpoint_path"]), X_va, temp_dir=tmp_path / "t")
    assert rc["reload_verified"] is True and rc["max_abs_diff"] < 1e-5

    ev = threading.Event(); ev.set()
    c_res = train_wm_model(cfg, X_tr, X_va, output_dir=tmp_path / "c", cancel_event=ev)
    assert c_res["status"] == "CANCELLED" and c_res["epochs_completed"] == 0

    ev2 = threading.Event()
    p_res = train_wm_model(cfg, X_tr, X_va, output_dir=tmp_path / "r", cancel_event=ev2, epoch_callback=lambda i: ev2.set() if i["epoch"] >= 1 else None)
    assert p_res["epochs_completed"] == 1
    r_res = train_wm_model(cfg, X_tr, X_va, output_dir=tmp_path / "r", resume_from=Path(p_res["resume_state_path"]))
    assert r_res["status"] == "COMPLETED" and r_res["epochs_completed"] == 3


def test_pwm_99d_api_endpoints():
    from api.main import app
    client = TestClient(app)
    assert client.get("/api/v3/predictive-world-model/phase9-9d/summary").status_code == 200
    assert client.get("/api/v3/predictive-world-model/phase9-9d/runs").status_code == 200
