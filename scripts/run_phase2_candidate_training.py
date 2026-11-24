"""Execution Script for Phase 2: Real-Data Candidate World Model Training.

Trains and benchmarks three candidate World Model architectures on real CIC-IDS2017 data:
1. Candidate A: GRU (GRUDynamicsWorldModel)
2. Candidate B: GRU + Attention (GRUAttentionDynamicsWorldModel)
3. Candidate C: Temporal Context Residual (TemporalContextResidualModel)

Evaluates on identical holdout test split against:
- Persistence Baseline
- Mean-State Baseline
- Production World Model (frozen reference)
And on Protocol C unseen attack families (Infiltration and Bot).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Ensure src is in python path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

import numpy as np
import torch

from shield_rca.world_model.candidate_manager import (
    CandidateArtifactManager,
    DEFAULT_CANDIDATE_ROOT,
    PRODUCTION_CHECKPOINT_PATH,
)
from shield_rca.world_model.checkpoint import load_world_model_checkpoint
from shield_rca.world_model.cicids2017_candidate_pipeline import (
    EXPECTED_PRODUCTION_SHA256,
    assert_production_checkpoint_preserved,
    compute_production_checkpoint_hash,
    evaluate_candidate_model,
    evaluate_mean_state_baseline,
    evaluate_persistence_baseline,
    evaluate_protocol_c_unseen_anomaly,
    load_and_prepare_cicids2017_data,
    train_single_candidate,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("Phase2Training")


def run_phase2_training(
    archive_path: str = "D:/TRINETRA/file/archive.zip",
    max_flows_per_session: int = 6000,
    max_epochs: int = 10,
    batch_size: int = 32,
    seed: int = 42,
    force_retrain: bool = False,
) -> dict[str, Any]:
    """Execute complete Phase 2 candidate training and comparative benchmarking."""
    print("=" * 80)
    print("TRINETRA PHASE 2: REAL-DATA CANDIDATE WORLD MODEL TRAINING")
    print("=" * 80)

    # 1. Pre-execution production checkpoint verification
    print("\n[Step 1] Cryptographic Production Checkpoint Verification...")
    initial_hash = compute_production_checkpoint_hash()
    print(f"Production Checkpoint: {PRODUCTION_CHECKPOINT_PATH}")
    print(f"Computed SHA-256:      {initial_hash}")
    assert initial_hash == EXPECTED_PRODUCTION_SHA256, (
        f"Production checkpoint altered! Expected {EXPECTED_PRODUCTION_SHA256}, got {initial_hash}"
    )
    print(">> PRODUCTION CHECKPOINT PRESERVED: MATCH VERIFIED.")

    # 2. Data Ingestion & Protocol A Chronological Partitioning
    print("\n[Step 2] Ingesting Real CIC-IDS2017 Flows & Encoding 280-D States...")
    manager = CandidateArtifactManager(root_dir=DEFAULT_CANDIDATE_ROOT)
    t_start_data = time.time()

    data = load_and_prepare_cicids2017_data(
        archive_path=archive_path,
        max_flows_per_session=max_flows_per_session,
        window_size=20,
        window_stride=10,
        sequence_length=5,
        horizons=[1, 3, 5],
        train_ratio=0.70,
        val_ratio=0.15,
        test_ratio=0.15,
    )
    t_data_duration = time.time() - t_start_data

    print(f"Total raw flows ingested:  {data.total_raw_flows:,}")
    print(f"Session distribution:     {data.session_counts}")
    print(f"Train multi-horizon pairs: {data.train_count:,}")
    print(f"Val multi-horizon pairs:   {data.val_count:,}")
    print(f"Test multi-horizon pairs:  {data.test_count:,}")
    print(f"Data Preparation Time:     {t_data_duration:.2f}s")

    # 3. Stage A — Calibration Run
    print("\n[Step 3] Stage A: Calibration Run on Representative Sample...")
    t_cal_start = time.time()

    # Verify forward and backward pass on small mini-batch
    k1_batch = data.train_ds.get_horizon(1)
    x_sample = torch.from_numpy(k1_batch.current_states[:16]).float()
    y_sample = torch.from_numpy(k1_batch.target_states[:16]).float()
    k_sample = torch.full((16,), 1, dtype=torch.long)
    dt_sample = torch.from_numpy(k1_batch.delta_times[:16]).float()

    from shield_rca.world_model.candidates import (
        GRUDynamicsWorldModel,
        GRUAttentionDynamicsWorldModel,
        TemporalContextResidualModel,
    )

    models_to_calibrate = {
        "gru": GRUDynamicsWorldModel(state_dim=280, hidden_dim=128, num_layers=2),
        "gru_attention": GRUAttentionDynamicsWorldModel(state_dim=280, hidden_dim=128, num_layers=2),
        "temporal_residual": TemporalContextResidualModel(state_dim=280, hidden_dim=128, num_blocks=2),
    }

    cal_results: dict[str, Any] = {}
    loss_fn = torch.nn.SmoothL1Loss()

    for name, m in models_to_calibrate.items():
        m.train()
        pred = m(x_sample, k_sample, dt_sample)
        loss = loss_fn(pred, y_sample)
        loss.backward()
        param_count = sum(p.numel() for p in m.parameters() if p.requires_grad)
        cal_results[name] = {
            "parameters": param_count,
            "calibration_loss": float(loss.item()),
            "status": "CALIBRATION_OK",
        }
        print(f"  - {name:20s}: Parameters={param_count:,} | Cal Loss={loss.item():.4f} | Forward/Backward OK")

    t_cal_duration = time.time() - t_cal_start
    print(f"Stage A Calibration Completed in {t_cal_duration:.2f}s.")

    # 4. Stage B — Full Candidate Training
    print("\n[Step 4] Stage B: Full Candidate World Model Training...")
    candidate_keys = ["gru", "gru_attention", "temporal_residual"]
    candidate_dir_names = {
        "gru": "gru_cicids2017",
        "gru_attention": "gru_attention_cicids2017",
        "temporal_residual": "temporal_residual_cicids2017",
    }
    training_outputs: dict[str, Any] = {}

    for cand_key in candidate_keys:
        exp_dir = manager.root_dir / candidate_dir_names[cand_key]
        weights_file = exp_dir / "candidate_model.pt"
        manifest_file = exp_dir / "experiment_manifest.json"

        if weights_file.exists() and manifest_file.exists() and not force_retrain:
            print(f"\n--- Loading Pre-Trained Candidate: {cand_key.upper()} ({exp_dir.name}) ---")
            cand_model, cand_config, cand_manifest = manager.load_candidate_model(exp_dir)
            metrics_file = exp_dir / "training_history_metrics.json"
            history = []
            cand_duration = 0.0
            if metrics_file.exists():
                with open(metrics_file, "r", encoding="utf-8") as f:
                    m_data = json.load(f)
                    history = m_data.get("history", [])
                    cand_duration = m_data.get("duration", 0.0)
            best_val = cand_manifest.get("training_summary_metrics", {}).get("best_val_loss", 0.0)
            epochs = cand_manifest.get("training_summary_metrics", {}).get("epochs_completed", len(history))

            training_outputs[cand_key] = {
                "candidate_key": cand_key,
                "experiment_dir": exp_dir,
                "model": cand_model,
                "config": cand_config,
                "history": history,
                "best_val_loss": best_val,
                "epochs": epochs,
                "duration_seconds": cand_duration,
            }
            print(f"Loaded {cand_key.upper()} | Best Val Loss: {best_val:.4f} | Epochs: {epochs}")
        else:
            print(f"\n--- Training Candidate: {cand_key.upper()} ---")
            t_cand_start = time.time()
            res = train_single_candidate(
                candidate_key=cand_key,
                data=data,
                manager=manager,
                max_epochs=max_epochs,
                batch_size=batch_size,
                learning_rate=1e-3,
                patience=4,
                seed=seed,
            )
            t_cand_duration = time.time() - t_cand_start
            res["duration_seconds"] = t_cand_duration
            training_outputs[cand_key] = res
            print(f"Candidate {cand_key.upper()} finished in {t_cand_duration:.2f}s | Best Val Loss: {res['best_val_loss']:.4f} | Epochs: {res['epochs']}")

    # 5. Multi-Model Benchmark on Identical Holdout Test Set
    print("\n[Step 5] Evaluating All Models on Identical Protocol A Test Split...")
    eval_results: dict[str, Any] = {}

    # 5.1 Persistence Baseline
    print("Evaluating Persistence Baseline...")
    pers_eval = evaluate_persistence_baseline(data.test_ds, horizons=[1, 3, 5])
    eval_results["persistence"] = pers_eval

    # 5.2 Mean-State Baseline
    print("Evaluating Mean-State Baseline...")
    mean_eval = evaluate_mean_state_baseline(data.train_ds, data.test_ds, horizons=[1, 3, 5])
    eval_results["mean_state"] = mean_eval

    # 5.3 Production World Model (Frozen Reference)
    print("Evaluating Production World Model (Frozen Reference, Sine Dynamics Checkpoint)...")
    prod_model, prod_config, _ = load_world_model_checkpoint(PRODUCTION_CHECKPOINT_PATH.parent)
    prod_eval = evaluate_candidate_model(prod_model, data.test_ds, horizons=[1, 3, 5])
    eval_results["production_reference"] = prod_eval

    # 5.4 Candidate Models
    for cand_key in candidate_keys:
        print(f"Evaluating Candidate {cand_key.upper()}...")
        cand_model = training_outputs[cand_key]["model"]
        cand_eval = evaluate_candidate_model(cand_model, data.test_ds, horizons=[1, 3, 5])
        eval_results[cand_key] = cand_eval
        exp_dir = training_outputs[cand_key]["experiment_dir"]
        manager.save_metrics(exp_dir, "test", cand_eval)

    # 6. Protocol C Unseen Attack Generalization
    print("\n[Step 6] Protocol C Unseen Attack-Family Evaluation...")
    unseen_results: dict[str, Any] = {}
    for cand_key in candidate_keys:
        print(f"Testing Candidate {cand_key.upper()} on held-out Infiltration and Bot traffic...")
        u_res = evaluate_protocol_c_unseen_anomaly(
            model=training_outputs[cand_key]["model"],
            preprocessor=data.preprocessor,
            archive_path=archive_path,
        )
        unseen_results[cand_key] = u_res
        exp_dir = training_outputs[cand_key]["experiment_dir"]
        manager.save_metrics(exp_dir, "unseen_attack", u_res)

    # 7. Post-execution production checkpoint verification
    print("\n[Step 7] Post-Training Production Checkpoint Invariant Verification...")
    final_hash = compute_production_checkpoint_hash()
    print(f"Post-Training Hash: {final_hash}")
    assert final_hash == EXPECTED_PRODUCTION_SHA256, (
        f"CRITICAL SECURITY FAILURE: Production checkpoint hash was modified during training!\n"
        f"Expected: {EXPECTED_PRODUCTION_SHA256}\n"
        f"Actual:   {final_hash}"
    )
    print(">> PRODUCTION CHECKPOINT PRESERVED: SHA-256 MATCH CONFIRMED.")

    # 8. Compile and Save Comprehensive Summary JSON
    summary_file = DEFAULT_CANDIDATE_ROOT / "phase2_candidate_training_summary.json"
    summary_data = {
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
        "production_checkpoint_hash": final_hash,
        "hash_verified": True,
        "safe_mode": True,
        "dataset_metadata": {
            "total_raw_flows": data.total_raw_flows,
            "session_counts": data.session_counts,
            "train_pairs": data.train_count,
            "val_pairs": data.val_count,
            "test_pairs": data.test_count,
            "horizons": [1, 3, 5],
            "sequence_length": 5,
        },
        "calibration_results": cal_results,
        "training_summaries": {
            k: {
                "experiment_dir": str(v["experiment_dir"]),
                "best_val_loss": v["best_val_loss"],
                "epochs": v["epochs"],
                "duration_seconds": v["duration_seconds"],
                "config": v["config"],
            }
            for k, v in training_outputs.items()
        },
        "evaluation_results": eval_results,
        "unseen_attack_results": unseen_results,
    }

    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2)

    print(f"\nSaved Phase 2 Candidate Training Summary to: {summary_file}")
    return summary_data


if __name__ == "__main__":
    results = run_phase2_training()
