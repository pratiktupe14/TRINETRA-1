"""Focused unit & integration tests for TRINETRA v3.0 Phase 9.7.1 neural training engine."""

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

from shield_rca.v3.anomaly_intelligence.training_engine import (
    TrainingConfig,
    build_sequence_windows,
    check_training_gates,
    score_neural_model,
    train_neural_model,
    verify_fresh_process_reload,
)


def _synth_data(n_tr: int = 80, n_va: int = 32, dim: int = 8, seed: int = 3):
    rng = np.random.default_rng(seed)
    return rng.normal(0.0, 1.0, (n_tr, dim)).astype(np.float32), rng.normal(0.0, 1.0, (n_va, dim)).astype(np.float32)


def test_sequence_window_chronological_integrity():
    X = np.arange(40, dtype=np.float32).reshape(20, 2)
    y = np.arange(20, dtype=np.int64)
    Xw, yw = build_sequence_windows(X, seq_len=5, y=y)
    assert Xw.shape == (16, 5, 2)
    assert yw is not None and yw[0] == 4 and yw[-1] == 19
    assert np.array_equal(Xw[0, -1], X[4])


@pytest.mark.parametrize("arch,obj", [
    ("M5_DENSE_AE", "reconstruction"),
    ("M6_LSTM_AE", "reconstruction"),
    ("M7_GRU_AE", "reconstruction"),
    ("M8_CAUSAL_TCN", "causal_forecast"),
    ("M9_TRANSFORMER", "causal_forecast"),
    ("M10_VAE", "vae_elbo"),
])
def test_all_six_architectures_train_and_update_params(tmp_path: Path, arch: str, obj: str, monkeypatch: pytest.MonkeyPatch):
    # Deterministic virtual memory stub (8 GB free) so unit test verifies training math without lowering production gates.
    from types import SimpleNamespace
    import shield_rca.v3.anomaly_intelligence.training_engine as te
    monkeypatch.setattr(te.psutil, "virtual_memory", lambda: SimpleNamespace(total=16 * 1024**3, available=8 * 1024**3))
    X_tr, X_va = _synth_data(n_tr=64, n_va=24, dim=8)
    cfg = TrainingConfig(
        arch=arch, input_dim=8, hidden_dim=8, latent_dim=4, seq_len=5,
        batch_size=16, max_epochs=3, lr=2e-3, patience=5, seed=42, device="cpu",
        objective=obj, dataset_id="UNIT_FIXTURE",
    )
    res = train_neural_model(cfg, X_tr, X_va, output_dir=tmp_path)
    assert res.status == "COMPLETED"
    assert res.epochs_completed == 3
    assert res.param_changed is True and res.param_delta_l2 > 0.0
    assert res.initial_param_fingerprint != res.final_param_fingerprint
    assert len(res.train_loss_history) == 3 and len(res.val_loss_history) == 3
    assert all(np.isfinite(x) for x in res.train_loss_history + res.val_loss_history)
    assert Path(res.checkpoint_path).exists() and len(res.checkpoint_sha256) == 64

    sc = score_neural_model(Path(res.checkpoint_path), X_va, device="cpu")
    assert sc["n_scored"] > 0 and np.isfinite(sc["scores"]).all()
    if arch == "M10_VAE":
        assert len(res.train_kl_history) == 3 and len(res.train_recon_history) == 3


def test_checkpoint_fresh_process_reload_consistency(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from types import SimpleNamespace
    import shield_rca.v3.anomaly_intelligence.training_engine as te
    monkeypatch.setattr(te.psutil, "virtual_memory", lambda: SimpleNamespace(total=16 * 1024**3, available=8 * 1024**3))
    X_tr, X_va = _synth_data(n_tr=48, n_va=16, dim=6)
    cfg = TrainingConfig(
        arch="M5_DENSE_AE", input_dim=6, hidden_dim=8, latent_dim=3,
        batch_size=16, max_epochs=2, seed=11, device="cpu", dataset_id="RELOAD_TEST",
    )
    res = train_neural_model(cfg, X_tr, X_va, output_dir=tmp_path)
    rc = verify_fresh_process_reload(Path(res.checkpoint_path), X_va, temp_dir=tmp_path / "tmp")
    assert rc["reload_verified"] is True
    assert rc["max_abs_diff"] < 1e-5


def test_cooperative_cancel_and_interrupted_resume(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # Deterministic virtual memory stub (8 GB free) so unit test tests cancel/resume logic without lowering production defaults.
    from types import SimpleNamespace
    import shield_rca.v3.anomaly_intelligence.training_engine as te
    monkeypatch.setattr(te.psutil, "virtual_memory", lambda: SimpleNamespace(total=16 * 1024**3, available=8 * 1024**3))

    X_tr, X_va = _synth_data(n_tr=48, n_va=16, dim=6)
    ev = threading.Event()
    ev.set()
    cancelled = train_neural_model(
        TrainingConfig(arch="M5_DENSE_AE", input_dim=6, hidden_dim=8, latent_dim=3, max_epochs=4, device="cpu"),
        X_tr, X_va, output_dir=tmp_path / "c", cancel_event=ev,
    )
    assert cancelled.status == "CANCELLED" and cancelled.epochs_completed == 0

    stop_ev = threading.Event()
    def _stop(info: dict):
        if info["epoch"] >= 2:
            stop_ev.set()
    part = train_neural_model(
        TrainingConfig(arch="M5_DENSE_AE", input_dim=6, hidden_dim=8, latent_dim=3, max_epochs=4, patience=10, device="cpu"),
        X_tr, X_va, output_dir=tmp_path / "r", cancel_event=stop_ev, epoch_callback=_stop,
    )
    assert part.status == "CANCELLED" and part.epochs_completed == 2
    assert part.resume_state_path and Path(part.resume_state_path).exists()
    resumed = train_neural_model(
        TrainingConfig(arch="M5_DENSE_AE", input_dim=6, hidden_dim=8, latent_dim=3, max_epochs=4, patience=10, device="cpu"),
        X_tr, X_va, output_dir=tmp_path / "r", resume_from=Path(part.resume_state_path),
    )
    assert resumed.status == "COMPLETED" and resumed.epochs_completed == 4


def test_production_ram_gate_blocks_low_memory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from types import SimpleNamespace
    import shield_rca.v3.anomaly_intelligence.training_engine as te
    monkeypatch.setattr(te.psutil, "virtual_memory", lambda: SimpleNamespace(total=16 * 1024**3, available=int(0.8 * 1024**3)))
    gate = check_training_gates("cpu")
    assert gate["allowed"] is False and any("BLOCKED_LOW_RAM_CPU" in b for b in gate["blockers"])
    X_tr, X_va = _synth_data(n_tr=32, n_va=16, dim=6)
    res = train_neural_model(
        TrainingConfig(arch="M5_DENSE_AE", input_dim=6, hidden_dim=8, latent_dim=3, max_epochs=2, device="cpu"),
        X_tr, X_va, output_dir=tmp_path / "lowram",
    )
    assert res.status == "BLOCKED_RESOURCE" and res.epochs_completed == 0


def test_training_api_jobs_and_cancel_auth_and_path_safety(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    token = "test-aii-token-971"
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", token)
    monkeypatch.setenv("TRINETRA_RESEARCH_V3_ROOT", str(tmp_path / "res971"))
    monkeypatch.setenv("TRINETRA_ANOMALY_V3_DB_PATH", str(tmp_path / "res971" / "ai.sqlite"))

    from api.main import app

    client = TestClient(app)
    assert client.get("/api/v3/anomaly-intelligence/training/jobs").status_code == 200
    assert client.get("/api/v3/anomaly-intelligence/training/jobs/missing_job").status_code == 404
    assert client.get("/api/v3/anomaly-intelligence/training/jobs/bad$id").status_code == 400
    assert client.post("/api/v3/anomaly-intelligence/training/jobs/exp_test_01/cancel").status_code == 401
    r_ok = client.post(
        "/api/v3/anomaly-intelligence/training/jobs/exp_test_01/cancel",
        headers={"X-TRINETRA-Token": token},
    )
    assert r_ok.status_code == 200 and r_ok.json()["status"] == "CANCEL_REQUESTED"
    assert (tmp_path / "res971" / "temporary" / "cancel_exp_test_01.flag").exists()
    assert check_training_gates("cpu")["ram_total_gb"] > 0
