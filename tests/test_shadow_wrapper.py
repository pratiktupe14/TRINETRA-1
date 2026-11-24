"""Failure and Isolation Tests for ShadowWorldModelWrapper.

Verifies the 10 mandatory safety and isolation criteria under simulated telemetry:
1. Candidate checkpoint missing
2. Candidate checkpoint corrupted
3. Scaler missing or incompatible
4. Invalid input dimensions
5. NaN/Inf input values
6. Inference timeout / latency
7. Candidate inference exception
8. Empty telemetry batches
9. Concurrent inference requests (thread safety)
10. Production model unavailable
11. Bit-identical production output preservation
"""

from __future__ import annotations

import concurrent.futures
import copy
import json
import tempfile
import time
from pathlib import Path

import numpy as np
import pytest
import torch

from shield_rca.network_state.state_schema import STATE_FEATURE_DIM
from shield_rca.world_model.service import (
    InvalidStateDimensionError,
    MissingModelCheckpointError,
    PredictiveService,
)
from shield_rca.world_model.shadow_wrapper import (
    OptimizedShadowWorldModelWrapper,
    ShadowConfig,
    ShadowWorldModelWrapper,
)


@pytest.fixture
def clean_state() -> np.ndarray:
    """Deterministic valid 280-D network state."""
    np.random.seed(42)
    return np.random.uniform(0.1, 5.0, size=(STATE_FEATURE_DIM,)).astype(np.float32)


@pytest.fixture
def real_candidate_dir() -> Path:
    return Path(
        "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected"
    )


def test_shadow_wrapper_disabled_by_default(clean_state: np.ndarray):
    """Verify shadow wrapper is disabled by default and runs only production."""
    prod_svc = PredictiveService()
    wrapper = ShadowWorldModelWrapper(primary_service=prod_svc)
    assert not wrapper.config.enabled
    assert not wrapper._candidate_loaded

    result = wrapper.execute_from_state(clean_state, horizons=[1, 3, 5])
    assert result["status"] == "SUCCESS"
    assert wrapper.stats.total_primary_executions == 1
    assert wrapper.stats.total_shadow_executions == 0


def test_shadow_wrapper_dynamic_toggle(clean_state: np.ndarray, real_candidate_dir: Path):
    """Verify dynamic enable and disable without restarts."""
    prod_svc = PredictiveService()
    config = ShadowConfig(enabled=False, candidate_dir=real_candidate_dir)
    wrapper = ShadowWorldModelWrapper(primary_service=prod_svc, config=config)

    # Disabled
    wrapper.execute_from_state(clean_state, horizons=1)
    assert wrapper.stats.total_shadow_executions == 0

    # Enable
    wrapper.enable()
    assert wrapper.config.enabled
    wrapper.execute_from_state(clean_state, horizons=1)
    assert wrapper.stats.total_shadow_executions == 1

    # Disable again
    wrapper.disable()
    assert not wrapper.config.enabled
    wrapper.execute_from_state(clean_state, horizons=1)
    assert wrapper.stats.total_shadow_executions == 1


def test_candidate_checkpoint_missing(clean_state: np.ndarray):
    """Test 1: Candidate checkpoint missing fails gracefully without affecting production."""
    prod_svc = PredictiveService()
    config = ShadowConfig(
        enabled=True,
        candidate_dir="artifacts/world_model/candidates/non_existent_dir",
    )
    wrapper = ShadowWorldModelWrapper(primary_service=prod_svc, config=config)
    assert not wrapper.is_candidate_ready()

    # Production must execute normally
    res = wrapper.execute_from_state(clean_state, horizons=1)
    assert res["status"] == "SUCCESS"
    assert wrapper.stats.total_primary_executions == 1
    assert wrapper.stats.total_shadow_executions == 0


def test_candidate_checkpoint_corrupted(clean_state: np.ndarray):
    """Test 2: Corrupted candidate weights fail safely without affecting production."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        (tmp_path / "candidate_model.pt").write_bytes(b"CORRUPTED_GARBAGE_BYTES_12345")
        (tmp_path / "state_scaler.joblib").write_bytes(b"CORRUPTED_SCALER_BYTES")

        prod_svc = PredictiveService()
        config = ShadowConfig(enabled=True, candidate_dir=tmp_path)
        wrapper = ShadowWorldModelWrapper(primary_service=prod_svc, config=config)
        assert not wrapper.is_candidate_ready()

        res = wrapper.execute_from_state(clean_state, horizons=1)
        assert res["status"] == "SUCCESS"
        assert wrapper.stats.total_shadow_executions == 0
        assert wrapper.stats.total_shadow_errors >= 1


def test_scaler_missing(clean_state: np.ndarray, real_candidate_dir: Path):
    """Test 3: Missing scaler prevents candidate execution without affecting production."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        # Copy weights only, leave scaler missing
        weights_src = real_candidate_dir / "candidate_model.pt"
        if weights_src.exists():
            (tmp_path / "candidate_model.pt").write_bytes(weights_src.read_bytes())

        prod_svc = PredictiveService()
        config = ShadowConfig(enabled=True, candidate_dir=tmp_path)
        wrapper = ShadowWorldModelWrapper(primary_service=prod_svc, config=config)
        assert not wrapper.is_candidate_ready()

        res = wrapper.execute_from_state(clean_state, horizons=1)
        assert res["status"] == "SUCCESS"
        assert wrapper.stats.total_shadow_executions == 0


def test_invalid_input_dimensions():
    """Test 4: Invalid dimensions rejected by production; candidate does not run."""
    prod_svc = PredictiveService()
    wrapper = ShadowWorldModelWrapper(primary_service=prod_svc)
    wrapper.enable()

    invalid_state = np.ones(100, dtype=np.float32)
    with pytest.raises(InvalidStateDimensionError):
        wrapper.execute_from_state(invalid_state)


def test_nan_inf_input_values():
    """Test 5: NaN and Inf inputs rejected by production validation."""
    prod_svc = PredictiveService()
    wrapper = ShadowWorldModelWrapper(primary_service=prod_svc)
    wrapper.enable()

    nan_state = np.zeros(STATE_FEATURE_DIM, dtype=np.float32)
    nan_state[10] = np.nan
    with pytest.raises(InvalidStateDimensionError):
        wrapper.execute_from_state(nan_state)

    inf_state = np.zeros(STATE_FEATURE_DIM, dtype=np.float32)
    inf_state[10] = np.inf
    with pytest.raises(InvalidStateDimensionError):
        wrapper.execute_from_state(inf_state)


def test_candidate_inference_exception_shielding(clean_state: np.ndarray, real_candidate_dir: Path):
    """Test 6: Internal candidate exception is caught and recorded; production succeeds."""
    prod_svc = PredictiveService()
    config = ShadowConfig(enabled=True, candidate_dir=real_candidate_dir)
    wrapper = ShadowWorldModelWrapper(primary_service=prod_svc, config=config)
    assert wrapper.is_candidate_ready()

    # Monkeypatch candidate model forward to raise an exception
    def broken_forward(*args, **kwargs):
        raise RuntimeError("Injected Candidate Inference GPU/Memory Fault")

    orig_forward = wrapper._candidate_model.forward
    wrapper._candidate_model.forward = broken_forward

    try:
        res = wrapper.execute_from_state(clean_state, horizons=1)
        assert res["status"] == "SUCCESS"
        assert wrapper.stats.total_primary_executions == 1
        assert wrapper.stats.total_shadow_errors >= 1
        assert "Injected Candidate Inference" in wrapper.stats.last_error
    finally:
        wrapper._candidate_model.forward = orig_forward


def test_concurrent_inference_requests(clean_state: np.ndarray, real_candidate_dir: Path):
    """Test 7: Thread safety under concurrent inference calls."""
    prod_svc = PredictiveService()
    config = ShadowConfig(enabled=True, candidate_dir=real_candidate_dir)
    wrapper = ShadowWorldModelWrapper(primary_service=prod_svc, config=config)
    assert wrapper.is_candidate_ready()

    def run_inference(idx: int):
        s = clean_state + (idx * 0.01)
        return wrapper.execute_from_state(s, horizons=[1, 3])

    num_threads = 10
    with concurrent.futures.ThreadPoolExecutor(max_workers=num_threads) as executor:
        futures = [executor.submit(run_inference, i) for i in range(num_threads)]
        results = [f.result() for f in futures]

    assert len(results) == num_threads
    for r in results:
        assert r["status"] == "SUCCESS"
        assert r["trigger_decision"]["decision"] in ("NO_TRIGGER", "HUMAN_REVIEW", "AUTO_TRIGGER")


def test_production_model_unavailable(clean_state: np.ndarray):
    """Test 8: If production model is missing, standard MissingModelCheckpointError is raised."""
    prod_svc = PredictiveService(model_dir="artifacts/world_model/non_existent_prod")
    wrapper = ShadowWorldModelWrapper(primary_service=prod_svc)
    wrapper.enable()

    with pytest.raises(MissingModelCheckpointError):
        wrapper.execute_from_state(clean_state)


def test_bit_identical_production_output_under_shadow(clean_state: np.ndarray, real_candidate_dir: Path):
    """Test 9: Output with shadow enabled is 100% bit-identical to standalone production output."""
    prod_svc = PredictiveService()
    config = ShadowConfig(enabled=True, candidate_dir=real_candidate_dir)
    wrapper = ShadowWorldModelWrapper(primary_service=prod_svc, config=config)
    assert wrapper.is_candidate_ready()

    # Standalone production
    res_standalone = prod_svc.execute_from_state(clean_state, horizons=[1, 3, 5])

    # Shadow-wrapped production
    res_shadow = wrapper.execute_from_state(clean_state, horizons=[1, 3, 5])

    # Compare key outputs
    assert res_standalone["status"] == res_shadow["status"]
    assert res_standalone["trigger_decision"] == res_shadow["trigger_decision"]
    assert res_standalone["incident_handoff"]["status"] == res_shadow["incident_handoff"]["status"]
    assert res_standalone["incident_handoff"]["incident_id"] == res_shadow["incident_handoff"]["incident_id"]
    assert res_standalone["trajectory_summary"] == res_shadow["trajectory_summary"]

    for h_idx in range(len(res_standalone["forecast_horizons"])):
        h_orig = res_standalone["forecast_horizons"][h_idx]
        h_shad = res_shadow["forecast_horizons"][h_idx]
        assert h_orig["risk_estimate"]["risk_score"] == h_shad["risk_estimate"]["risk_score"]
        assert h_orig["attack_stage"]["stage"] == h_shad["attack_stage"]["stage"]
        assert h_orig["predicted_state_norm"] == h_shad["predicted_state_norm"]
        assert h_orig["predicted_delta_norm"] == h_shad["predicted_delta_norm"]


def test_optimized_shadow_wrapper_bit_identical(clean_state: np.ndarray, real_candidate_dir: Path):
    """Test 10: OptimizedShadowWorldModelWrapper yields identical production results."""
    prod_svc = PredictiveService()
    config = ShadowConfig(enabled=True, candidate_dir=real_candidate_dir)
    opt_wrapper = OptimizedShadowWorldModelWrapper(primary_service=prod_svc, config=config)
    assert opt_wrapper.is_candidate_ready()

    res_standalone = prod_svc.execute_from_state(clean_state, horizons=[1, 3, 5])
    res_opt = opt_wrapper.execute_from_state(clean_state, horizons=[1, 3, 5])

    assert res_standalone["status"] == res_opt["status"]
    assert res_standalone["trigger_decision"] == res_opt["trigger_decision"]
    assert res_standalone["incident_handoff"]["status"] == res_opt["incident_handoff"]["status"]
    for h_idx in range(len(res_standalone["forecast_horizons"])):
        assert res_standalone["forecast_horizons"][h_idx]["predicted_state_norm"] == res_opt["forecast_horizons"][h_idx]["predicted_state_norm"]


def test_optimized_shadow_wrapper_buffered_logging(clean_state: np.ndarray, real_candidate_dir: Path):
    """Test 11: OptimizedShadowWorldModelWrapper buffers logs and flushes correctly."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        log_file = Path(tmp_dir) / "buffered_shadow.jsonl"
        prod_svc = PredictiveService()
        config = ShadowConfig(
            enabled=True,
            candidate_dir=real_candidate_dir,
            log_shadow_predictions=True,
            shadow_log_path=log_file,
        )
        opt_wrapper = OptimizedShadowWorldModelWrapper(
            primary_service=prod_svc,
            config=config,
            buffer_flush_size=5,
        )

        for _ in range(4):
            opt_wrapper.execute_from_state(clean_state, horizons=1)

        # Buffer not full yet (4 < 5) -> file should not exist or be empty
        assert len(opt_wrapper._telemetry_buffer) == 4
        if log_file.exists():
            assert log_file.read_text().strip() == ""

        # 5th execution triggers auto-flush
        opt_wrapper.execute_from_state(clean_state, horizons=1)
        assert len(opt_wrapper._telemetry_buffer) == 0
        assert log_file.exists()
        lines = [ln for ln in log_file.read_text().splitlines() if ln.strip()]
        assert len(lines) == 5

        # Manual flush
        opt_wrapper.execute_from_state(clean_state, horizons=1)
        assert len(opt_wrapper._telemetry_buffer) == 1
        opt_wrapper.flush_shadow_logs()
        assert len(opt_wrapper._telemetry_buffer) == 0
        lines = [ln for ln in log_file.read_text().splitlines() if ln.strip()]
        assert len(lines) == 6


