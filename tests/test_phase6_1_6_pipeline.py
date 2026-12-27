"""Unit & contract tests for TRINETRA Phase 6.1.6 resource-optimized pipeline & Candidate D trainer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from shield_rca.forecasting_research.memmap_streaming import (
    COLLECTOR_CIC2017_FLOW_INDEX,
    MemmapStateStore,
    StagedDatasetMaterializer,
    atomic_write_json,
)
from shield_rca.forecasting_research.resource_preflight import (
    ResourceMonitor,
    ResourceThresholds,
    redirect_caches_to_d,
)
from shield_rca.forecasting_research.sequence_partitions import CausalSequenceIndexDataset, SequenceSpec
from shield_rca.world_model.candidate_d import MultiScaleGroupGatedTCN
from shield_rca.world_model.candidate_d_trainer import (
    AdaptiveTrainingConfig,
    CandidateDAdaptiveTrainer,
    EarlyStopping,
)


def test_redirect_caches_to_d_and_atomic_json(tmp_path: Path) -> None:
    cache_map = redirect_caches_to_d(tmp_path / "d_cache")
    for k in ("TMP", "TEMP", "CUDA_CACHE_PATH", "TORCHINDUCTOR_CACHE_DIR", "JOBLIB_TEMP_FOLDER", "MPLCONFIGDIR"):
        assert k in cache_map and os.environ[k] == cache_map[k]
        assert Path(cache_map[k]).is_dir()
    assert os.environ["OPENBLAS_NUM_THREADS"] == "1"

    target = tmp_path / "nested" / "ckpt.json"
    atomic_write_json(target, {"epoch": 3, "ok": True})
    assert json.loads(target.read_text(encoding="utf-8")) == {"epoch": 3, "ok": True}
    assert not list(target.parent.glob("*.tmp"))


def test_resource_monitor_runtime_c_and_delta_guards() -> None:
    mon = ResourceMonitor(
        ResourceThresholds(min_c_free_gb=99999.0),
        enforce_c_drive=True,
        min_runtime_c_gb=99999.0,
    )
    ok, reason = mon.check_safe(full_corpus_mode=False)
    assert ok is False and "C:" in reason
    deltas = mon.measure_drive_deltas_mb()
    assert "c_consumption_delta_mb" in deltas and "d_consumption_delta_mb" in deltas


def test_staged_materializer_pauses_cleanly_when_guarded(tmp_path: Path) -> None:
    mat = StagedDatasetMaterializer(tmp_path / "staged", full_corpus_mode=True)
    # Trigger deterministic pause on low headroom in full_corpus_mode=True (C: < 15GB or RAM < 4GB, or force high threshold)
    mat.monitor = ResourceMonitor(ResourceThresholds(min_c_free_gb=99999.0), enforce_c_drive=True)
    res_a = mat.run_stage_a_cic2017(Path("nonexistent.zip"), ["Monday-WorkingHours"])
    assert res_a["status"] == "PAUSED_BY_RESOURCE_GUARD"
    assert res_a["sessions_committed_this_run"] == 0

    res_c = mat.run_stage_c_ctu13([(Path("nonexistent.binetflow"), "scenario_1", "Neris")])
    assert res_c["status"] == "PAUSED_BY_RESOURCE_GUARD"
    assert (tmp_path / "staged" / "stage_c_ctu13_65d" / "checkpoint.json").is_file()


def test_candidate_d_trainer_isolation_accum_resume_and_pause(tmp_path: Path) -> None:
    model = MultiScaleGroupGatedTCN(state_dim=16, horizons=(1, 3, 5))

    with pytest.raises(ValueError):
        CandidateDAdaptiveTrainer(
            model,
            AdaptiveTrainingConfig(isolated_checkpoint_dir="artifacts/world_model/best_model.pt", device="cpu"),
        )
    with pytest.raises(ValueError):
        CandidateDAdaptiveTrainer(
            model,
            AdaptiveTrainingConfig(isolated_checkpoint_dir="artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected", device="cpu"),
        )

    rng = np.random.default_rng(11)
    n = 48
    z = rng.normal(size=(n, 16)).astype(np.float32)
    anchors = np.arange(7, n - 5, dtype=np.int64)
    ds = CausalSequenceIndexDataset(
        z_states=z,
        masks=np.ones_like(z),
        provenance=np.zeros((n, 4), dtype=np.float32),
        labels=np.zeros(n, dtype=np.int64),
        anchors=anchors,
        delta_t_sec=30.0,
        time_unit="seconds",
        spec=SequenceSpec(context_len=8, horizons=(1, 3, 5)),
    )

    ckpt_dir = tmp_path / "cand_d_iso"
    cfg = AdaptiveTrainingConfig(
        isolated_checkpoint_dir=str(ckpt_dir),
        device="cpu",
        precision="FP32",
        physical_batch_size=8,
        target_effective_batch=16,  # grad_accum_steps=2
        max_epochs=4,
        enforce_c_drive_guard=False,
        min_runtime_ram_gb=0.05,
        min_runtime_d_gb=0.1,
    )
    assert cfg.grad_accum_steps == 2

    trainer1 = CandidateDAdaptiveTrainer(model, cfg)
    r1 = trainer1.fit_epochs(ds, ds, epochs_to_run=2)
    assert r1["status"] == "COMPLETED_REQUESTED_EPOCHS" and r1["epoch"] == 2
    assert (ckpt_dir / "checkpoint_last.pt").is_file()
    assert (ckpt_dir / "checkpoint_best.pt").is_file()

    # Resume from atomic checkpoint and verify exact epoch continuation
    trainer2 = CandidateDAdaptiveTrainer(MultiScaleGroupGatedTCN(state_dim=16, horizons=(1, 3, 5)), cfg)
    assert trainer2.resume_if_available() is True
    assert trainer2.epoch == 2
    r2 = trainer2.fit_epochs(ds, ds, epochs_to_run=1)
    assert r2["epoch"] == 3 and len(r2["history"]) == 3

    # Verify automatic resource pause saves atomic checkpoint without crashing
    cfg_pause = AdaptiveTrainingConfig(
        isolated_checkpoint_dir=str(ckpt_dir),
        device="cpu",
        physical_batch_size=8,
        target_effective_batch=16,
        min_runtime_ram_gb=99999.0,  # Immediate safe pause trigger
        enforce_c_drive_guard=False,
    )
    trainer3 = CandidateDAdaptiveTrainer(MultiScaleGroupGatedTCN(state_dim=16, horizons=(1, 3, 5)), cfg_pause)
    assert trainer3.resume_if_available() is True
    r3 = trainer3.fit_epochs(ds, ds, epochs_to_run=2)
    assert r3["status"] == "PAUSED_BY_RESOURCE_GUARD"
    assert r3["epoch"] == 3  # Did not drop or corrupt previously committed epoch 3
