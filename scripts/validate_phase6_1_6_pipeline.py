r"""TRINETRA Phase 6.1.6 Resource-Optimized Pipeline & Adaptive GPU Benchmark Validator."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import sys
import types
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "max_split_size_mb:32")

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


def _install_stubs() -> None:
    pkgs = {
        "shield_rca": SRC_ROOT / "shield_rca",
        "shield_rca.network_state": SRC_ROOT / "shield_rca" / "network_state",
        "shield_rca.world_model": SRC_ROOT / "shield_rca" / "world_model",
        "shield_rca.forecasting_research": SRC_ROOT / "shield_rca" / "forecasting_research",
    }
    for name, path in pkgs.items():
        if name not in sys.modules:
            m = types.ModuleType(name)
            m.__path__ = [str(path)]
            sys.modules[name] = m


def _load(qual: str, fp: Path):
    sp = importlib.util.spec_from_file_location(qual, str(fp))
    assert sp and sp.loader
    mod = importlib.util.module_from_spec(sp)
    sys.modules[qual] = mod
    sp.loader.exec_module(mod)
    return mod


def run_staged_smoke() -> None:
    sys.path.insert(0, str(SRC_ROOT))
    from shield_rca.forecasting_research.memmap_streaming import StagedDatasetMaterializer, atomic_write_json
    from shield_rca.forecasting_research.resource_preflight import redirect_caches_to_d

    redirect_caches_to_d()
    out_dir = Path(r"D:\TRINETRA\tmp\phase6_1_6_staged_smoke")
    if out_dir.exists():
        shutil.rmtree(out_dir, ignore_errors=True)

    # Bounded individual dataset execution (enforcing D: isolation without full 39M dump)
    mat = StagedDatasetMaterializer(out_dir, full_corpus_mode=False)
    mat.monitor.min_runtime_ram_gb = 0.30
    res_a = mat.run_stage_a_cic2017(
        Path(r"D:\TRINETRA\file\archive.zip"),
        ["Monday-WorkingHours"],
        max_rows_per_session=3_000,
        capacity_rows=15_000,
    )
    res_b = mat.run_stage_b_cse2018(
        [Path(r"D:\sih 2026\CyberHeal\data\cic_ids2018\processed\Friday-16-02-2018_TrafficForML_CICFlowMeter.csv")],
        max_flows_per_file=3_000,
        capacity_rows=15_000,
    )
    res_c = mat.run_stage_c_ctu13(
        [(Path(r"D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset\5\capture20110815-2.binetflow"), "scenario_5", "Virut")],
        max_flows_per_scenario=5_000,
        capacity_rows=15_000,
    )
    # Test atomic resume skip on Stage A
    res_a_resume = mat.run_stage_a_cic2017(
        Path(r"D:\TRINETRA\file\archive.zip"),
        ["Monday-WorkingHours"],
        max_rows_per_session=3_000,
        capacity_rows=15_000,
    )
    assert res_a_resume["sessions_committed_this_run"] == 0

    summary = {
        "stage_a": res_a,
        "stage_a_resume_skipped": res_a_resume["sessions_committed_this_run"] == 0,
        "stage_b": res_b,
        "stage_c": res_c,
    }
    atomic_write_json(out_dir / "staged_smoke_summary.json", summary)
    print(json.dumps(summary, indent=2))


def run_gpu_opt_bench() -> None:
    _install_stubs()
    rp = _load("shield_rca.forecasting_research.resource_preflight", SRC_ROOT / "shield_rca" / "forecasting_research" / "resource_preflight.py")
    rp.redirect_caches_to_d()
    _load("shield_rca.network_state.state_schema", SRC_ROOT / "shield_rca" / "network_state" / "state_schema.py")
    _load("shield_rca.world_model.loss", SRC_ROOT / "shield_rca" / "world_model" / "loss.py")
    _load("shield_rca.world_model.time_conditioning", SRC_ROOT / "shield_rca" / "world_model" / "time_conditioning.py")
    cand = _load("shield_rca.world_model.candidate_d", SRC_ROOT / "shield_rca" / "world_model" / "candidate_d.py")
    _load("shield_rca.forecasting_research.memmap_streaming", SRC_ROOT / "shield_rca" / "forecasting_research" / "memmap_streaming.py")
    seq_mod = _load("shield_rca.forecasting_research.sequence_partitions", SRC_ROOT / "shield_rca" / "forecasting_research" / "sequence_partitions.py")
    tr_mod = _load("shield_rca.world_model.candidate_d_trainer", SRC_ROOT / "shield_rca" / "world_model" / "candidate_d_trainer.py")

    smoke_dir = Path(r"D:\TRINETRA\tmp\phase6_1_2_smoke")
    z_a = np.load(smoke_dir / "z_a.npy", mmap_mode="r")
    masks_a = np.load(smoke_dir / "masks_a.npy", mmap_mode="r")
    prov_a = np.load(smoke_dir / "prov_a.npy", mmap_mode="r")
    labels_a = np.load(smoke_dir / "labels_a.npy", mmap_mode="r")
    tr_anc = np.load(smoke_dir / "tr_anc_a.npy")

    spec = seq_mod.SequenceSpec(context_len=8, horizons=(1, 3, 5))
    ds_train = seq_mod.CausalSequenceIndexDataset(
        z_states=z_a, masks=masks_a, provenance=prov_a, labels=labels_a,
        anchors=tr_anc, delta_t_sec=0.0, time_unit="window_step", spec=spec,
    )

    bench = tr_mod.benchmark_adaptive_gpu_configs(ds_train, state_dim=280, steps_per_config=12)

    # Also validate 1-epoch atomic checkpoint save/resume via CandidateDAdaptiveTrainer on D:
    ckpt_dir = Path(r"D:\TRINETRA\tmp\phase6_1_6_trainer_smoke")
    if ckpt_dir.exists():
        shutil.rmtree(ckpt_dir, ignore_errors=True)
    rec = bench["recommended_primary"]
    cfg = tr_mod.AdaptiveTrainingConfig(
        isolated_checkpoint_dir=str(ckpt_dir),
        device=rec["device"],
        precision=rec["precision"],
        physical_batch_size=rec["physical_batch_size"],
        target_effective_batch=256,
        enforce_c_drive_guard=False,
        min_runtime_ram_gb=0.30,
    )
    trainer = tr_mod.CandidateDAdaptiveTrainer(cand.MultiScaleGroupGatedTCN(state_dim=280, horizons=(1, 3, 5)), cfg)
    res_fit = trainer.fit_epochs(ds_train, None, epochs_to_run=1)
    trainer2 = tr_mod.CandidateDAdaptiveTrainer(cand.MultiScaleGroupGatedTCN(state_dim=280, horizons=(1, 3, 5)), cfg)
    resumed = trainer2.resume_if_available()

    bench["trainer_atomic_resume_verified"] = bool(resumed and trainer2.epoch == 1 and res_fit["status"] == "COMPLETED_REQUESTED_EPOCHS")
    bench["trainer_smoke_result"] = res_fit
    bench["live_preflight"] = rp.check_resource_preflight()
    (REPO_ROOT / "TRINETRA_ADAPTIVE_GPU_CONFIGURATION.json").write_text(json.dumps(bench, indent=2), encoding="utf-8")
    print(json.dumps(bench, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("staged_smoke", "gpu_opt_bench"), required=True)
    args = ap.parse_args()
    if args.mode == "staged_smoke":
        run_staged_smoke()
    else:
        run_gpu_opt_bench()
