"""Execution Script for TRINETRA Phase 2.1: Full CIC-IDS2017 Candidate Validation.

Trains and rigorously benchmarks three candidate World Model architectures on the
full eligible CIC-IDS2017 dataset (~2.83M raw flow records across all 8 session CSVs):
1. Candidate A: GRU (GRUDynamicsWorldModel) -> artifacts/world_model/candidates/cic_ids2017/phase2_1_gru_full
2. Candidate B: GRU + Attention (GRUAttentionDynamicsWorldModel) -> artifacts/world_model/candidates/cic_ids2017/phase2_1_gru_attention_full
3. Candidate C: Temporal Context Residual (TemporalContextResidualModel) -> artifacts/world_model/candidates/cic_ids2017/phase2_1_temporal_residual_full

Evaluates on identical holdout test split against:
- Persistence Baseline (S_{t+k} = S_t)
- Mean-State Baseline (S_{t+k} = mu_train)
- Production World Model (frozen reference, synthetic sine checkpoint)
And on Protocol C unseen attack families (Infiltration and Botnet).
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
from shield_rca.world_model.phase2_1_full_pipeline import (
    EXPECTED_PRODUCTION_SHA256,
    assert_production_checkpoint_preserved,
    build_full_cicids2017_datasets,
    compute_production_checkpoint_hash,
    evaluate_full_candidate,
    evaluate_mean_state_baseline_full,
    evaluate_persistence_baseline_full,
    evaluate_protocol_c_unseen_full,
    run_stage_a_validation,
    train_full_candidate,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("Phase2_1_Runner")


def run_phase2_1_validation(
    archive_path: Path | str = Path(r"D:\TRINETRA\file\archive.zip"),
    max_epochs: int = 10,
    batch_size: int = 128,
    seed: int = 42,
    force_retrain: bool = False,
) -> dict[str, Any]:
    """Execute complete Phase 2.1 full-dataset candidate training and validation pipeline."""
    print("=" * 80)
    print("TRINETRA PHASE 2.1: FULL CIC-IDS2017 CANDIDATE VALIDATION")
    print("=" * 80)

    # 1. Pre-execution Cryptographic Verification
    print("\n[Step 1] Cryptographic Production Checkpoint Verification...")
    init_hash = compute_production_checkpoint_hash()
    print(f"Production Checkpoint: {PRODUCTION_CHECKPOINT_PATH}")
    print(f"Computed SHA-256:      {init_hash}")
    assert init_hash == EXPECTED_PRODUCTION_SHA256, "Initial SHA-256 mismatch!"
    print(">> PRODUCTION CHECKPOINT PRESERVED: MATCH VERIFIED.")

    # 2. Data Ingestion & State Window Construction
    print("\n[Step 2] Ingesting Full Eligible CIC-IDS2017 Records & Encoding 280-D States...")
    manager = CandidateArtifactManager(root_dir=DEFAULT_CANDIDATE_ROOT)
    t_data_start = time.time()

    package = build_full_cicids2017_datasets(
        archive_path=archive_path,
        window_size=20,
        window_stride=10,
        sequence_length=5,
        horizons=[1, 3, 5],
        train_ratio=0.70,
        val_ratio=0.15,
        test_ratio=0.15,
    )
    t_data_duration = time.time() - t_data_start

    print(f"Total raw records audited:     {package.total_raw_records:,}")
    print(f"Total usable records ingested: {package.total_usable_records:,}")
    print(f"Total 280-D State Windows:     {package.total_state_windows:,}")
    print(f"Train Pairs:                   {package.train_count:,}")
    print(f"Val Pairs:                     {package.val_count:,}")
    print(f"Test Pairs:                    {package.test_count:,}")
    print(f"Data Preparation Time:         {t_data_duration:.2f}s")

    # 3. Stage A: Full-Data Pipeline Validation
    print("\n[Step 3] Stage A: Full-Data Pipeline Validation...")
    t_stage_a_start = time.time()
    stage_a_res = run_stage_a_validation(package, manager)
    t_stage_a_dur = time.time() - t_stage_a_start
    print(f"Stage A Status:                {stage_a_res['status']} ({t_stage_a_dur:.2f}s)")
    for m_name, m_info in stage_a_res["models"].items():
        print(f"  - {m_name:20s}: Parameters={m_info['parameters']:,} | Cal Loss={m_info['loss']:.4f} | {m_info['status']}")

    # 4. Stage B: Full Candidate Training
    print("\n[Step 4] Stage B: Full Candidate World Model Training...")
    candidate_keys = ["gru", "gru_attention", "temporal_residual"]
    candidate_exp_names = {
        "gru": "phase2_1_gru_full",
        "gru_attention": "phase2_1_gru_attention_full",
        "temporal_residual": "phase2_1_temporal_residual_full",
    }
    training_outputs: dict[str, Any] = {}

    for cand_key in candidate_keys:
        exp_dir = manager.root_dir / candidate_exp_names[cand_key]
        weights_file = exp_dir / "candidate_model.pt"
        manifest_file = exp_dir / "experiment_manifest.json"

        if weights_file.exists() and manifest_file.exists() and not force_retrain:
            print(f"\n--- Loading Pre-Trained Full Candidate: {cand_key.upper()} ({exp_dir.name}) ---")
            cand_m, cand_cfg, cand_man = manager.load_candidate_model(exp_dir)
            metrics_file = exp_dir / "training_history_metrics.json"
            history = []
            dur = 0.0
            if metrics_file.exists():
                with open(metrics_file, "r", encoding="utf-8") as f:
                    h_d = json.load(f)
                    history = h_d.get("history", [])
                    dur = h_d.get("duration", 0.0)
            best_val = cand_man.get("training_summary_metrics", {}).get("best_val_loss", 0.0)
            epochs = cand_man.get("training_summary_metrics", {}).get("epochs_completed", len(history))

            training_outputs[cand_key] = {
                "candidate_key": cand_key,
                "experiment_dir": exp_dir,
                "model": cand_m,
                "config": cand_cfg,
                "history": history,
                "best_val_loss": best_val,
                "epochs": epochs,
                "duration_seconds": dur,
            }
            print(f"Loaded {cand_key.upper()} | Best Val Loss: {best_val:.4f} | Epochs: {epochs}")
        else:
            print(f"\n--- Training Full Candidate: {cand_key.upper()} ({exp_dir.name}) ---")
            t_cand_start = time.time()
            res = train_full_candidate(
                candidate_key=cand_key,
                package=package,
                manager=manager,
                max_epochs=max_epochs,
                batch_size=batch_size,
                learning_rate=1e-3,
                weight_decay=1e-4,
                patience=4,
                seed=seed,
            )
            t_cand_dur = time.time() - t_cand_start
            res["duration_seconds"] = t_cand_dur
            training_outputs[cand_key] = res
            print(f"Candidate {cand_key.upper()} finished in {t_cand_dur:.2f}s | Best Val Loss: {res['best_val_loss']:.4f} | Epochs: {res['epochs']}")

    # 5. Multi-Horizon Holdout Test Set Evaluation
    print("\n[Step 5] Evaluating All Models on Identical Full-Dataset Holdout Test Split...")
    eval_results: dict[str, Any] = {}

    # 5.1 Persistence Baseline
    print("Evaluating Persistence Baseline (S_{t+k} = S_t)...")
    pers_eval = evaluate_persistence_baseline_full(package.test_ds, batch_size=256, horizons=package.horizons)
    eval_results["persistence"] = pers_eval
    print(f"  Persistence MAE: {pers_eval['overall']['mae']:.4f} | MRE: {pers_eval['overall']['mre']*100:.2f}%")

    # 5.2 Mean-State Baseline
    print("Evaluating Mean-State Baseline (S_{t+k} = mu_train)...")
    mean_eval = evaluate_mean_state_baseline_full(package.train_ds, package.test_ds, batch_size=256, horizons=package.horizons)
    eval_results["mean_state"] = mean_eval
    print(f"  Mean-State MAE:  {mean_eval['overall']['mae']:.4f} | MRE: {mean_eval['overall']['mre']*100:.2f}%")

    # 5.3 Production World Model (Frozen Reference, Synthetic Sine Dynamics)
    print("Evaluating Production World Model (Frozen Reference, Synthetic Sine Dynamics)...")
    prod_model, _, _ = load_world_model_checkpoint(PRODUCTION_CHECKPOINT_PATH.parent)
    prod_eval = evaluate_full_candidate(prod_model, package.test_ds, batch_size=256, horizons=package.horizons)
    eval_results["production_reference"] = prod_eval
    print(f"  Production WM Loss: {prod_eval['overall']['loss']:.4f} | MAE: {prod_eval['overall']['mae']:.4f} | MRE: {prod_eval['overall']['mre']*100:.2f}%")

    # 5.4 Candidate Models
    for cand_key in candidate_keys:
        print(f"Evaluating Full Candidate {cand_key.upper()}...")
        cand_m = training_outputs[cand_key]["model"]
        cand_eval = evaluate_full_candidate(cand_m, package.test_ds, batch_size=256, horizons=package.horizons)
        eval_results[cand_key] = cand_eval
        exp_dir = training_outputs[cand_key]["experiment_dir"]
        manager.save_metrics(exp_dir, "test", cand_eval)
        print(f"  Candidate {cand_key.upper()} Loss: {cand_eval['overall']['loss']:.4f} | MAE: {cand_eval['overall']['mae']:.4f} | MRE: {cand_eval['overall']['mre']*100:.2f}%")

    # 6. Protocol C Unseen Attack Generalization
    print("\n[Step 6] Protocol C Unseen Attack-Family Evaluation...")
    unseen_results: dict[str, Any] = {}
    for cand_key in candidate_keys:
        print(f"Testing Candidate {cand_key.upper()} on held-out Infiltration and Bot traffic...")
        u_res = evaluate_protocol_c_unseen_full(
            model=training_outputs[cand_key]["model"],
            preprocessor=package.preprocessor,
            archive_path=archive_path,
        )
        unseen_results[cand_key] = u_res
        exp_dir = training_outputs[cand_key]["experiment_dir"]
        manager.save_metrics(exp_dir, "unseen_attack", u_res)

    # 7. Post-execution Production Checkpoint Invariant Verification
    print("\n[Step 7] Post-Execution Production Checkpoint Invariant Verification...")
    final_hash = compute_production_checkpoint_hash()
    print(f"Post-Execution Hash:   {final_hash}")
    assert final_hash == EXPECTED_PRODUCTION_SHA256, "CRITICAL: Production checkpoint was modified!"
    print(">> PRODUCTION CHECKPOINT PRESERVED: SHA-256 MATCH CONFIRMED.")

    # 8. Compile and Save Comprehensive Summary JSON
    summary_file = DEFAULT_CANDIDATE_ROOT / "phase2_1_candidate_validation_summary.json"
    summary_data = {
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
        "phase": "2.1",
        "production_checkpoint_hash": final_hash,
        "hash_verified": True,
        "safe_mode": True,
        "dataset_metadata": {
            "total_raw_records": package.total_raw_records,
            "total_usable_records": package.total_usable_records,
            "total_state_windows": package.total_state_windows,
            "session_counts": package.session_counts,
            "train_pairs": package.train_count,
            "val_pairs": package.val_count,
            "test_pairs": package.test_count,
            "horizons": package.horizons,
            "sequence_length": package.sequence_length,
        },
        "stage_a_validation": stage_a_res,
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

    print(f"\nSaved Phase 2.1 Candidate Validation Summary to: {summary_file}")
    return summary_data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run TRINETRA Phase 2.1 Full-Data Validation")
    parser.add_argument("--force-retrain", action="store_true", help="Force retraining even if candidate models exist")
    parser.add_argument("--epochs", type=int, default=6, help="Maximum epochs per candidate")
    parser.add_argument("--batch-size", type=int, default=256, help="Training batch size")
    args = parser.parse_args()

    results = run_phase2_1_validation(
        max_epochs=args.epochs,
        batch_size=args.batch_size,
        force_retrain=args.force_retrain,
    )
