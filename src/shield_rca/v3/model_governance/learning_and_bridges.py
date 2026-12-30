"""Training Governance, Incremental Learning, Federated Simulation, Intervention Audit & Bridges."""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path
from typing import Any

import numpy as np
import psutil
from sklearn.linear_model import SGDRegressor

from .config import (
    AUTO_RETRAIN_ENABLED,
    DATASET_ROOT,
    MIN_C_FREE_GB_FOR_GPU_TRAINING,
    MIN_RAM_FREE_GB_FOR_CPU_RESEARCH,
    MIN_RAM_FREE_GB_FOR_GPU_TRAINING,
    PRODUCTION_PROMOTION_ENABLED,
    RESEARCH_IMPROVEMENT_TARGET_PCT,
    DataQualityStatus,
    PromotionState,
)
from .models import PromotionDecision, TrainingProposal


def assess_training_resources() -> dict[str, Any]:
    """Check actual live RAM / C: / D: / battery against unchanged repository safety gates."""
    vm = psutil.virtual_memory()
    du_c = shutil.disk_usage("C:\\")
    du_d = shutil.disk_usage("D:\\")
    batt = psutil.sensors_battery()
    ram_free = vm.available / 1e9
    c_free = du_c.free / 1e9
    d_free = du_d.free / 1e9
    gpu_eligible = (c_free >= MIN_C_FREE_GB_FOR_GPU_TRAINING) and (ram_free >= MIN_RAM_FREE_GB_FOR_GPU_TRAINING)
    cpu_eligible = ram_free >= MIN_RAM_FREE_GB_FOR_CPU_RESEARCH
    return {
        "ram_available_gb": round(ram_free, 2),
        "ram_total_gb": round(vm.total / 1e9, 2),
        "c_free_gb": round(c_free, 2),
        "d_free_gb": round(d_free, 2),
        "battery_pct": batt.percent if batt else None,
        "power_plugged": batt.power_plugged if batt else None,
        "cpu_research_eligible": cpu_eligible,
        "gpu_full_training_eligible": gpu_eligible,
        "gpu_block_reason": "" if gpu_eligible else f"C: free {c_free:.2f} GB < {MIN_C_FREE_GB_FOR_GPU_TRAINING:.0f} GB gate (or RAM < {MIN_RAM_FREE_GB_FOR_GPU_TRAINING:.0f} GB)",
        "auto_retrain_enabled": AUTO_RETRAIN_ENABLED,
    }


def create_training_proposal(
    *,
    proposal_id: str,
    target_model_id: str,
    dataset_id: str,
    feature_contract: str,
    trigger_reason: str,
    quality_status: DataQualityStatus,
    operator_authorized: bool = False,
) -> TrainingProposal:
    """Governed training proposal: drift alerts NEVER launch auto-training."""
    res = assess_training_resources()
    eligible = res["cpu_research_eligible"] and quality_status != DataQualityStatus.REJECTED
    if quality_status == DataQualityStatus.REJECTED:
        status = "REJECTED_DATA_QUALITY"
    elif not eligible:
        status = "BLOCKED_RESOURCE"
    elif not operator_authorized:
        status = "PENDING_AUTHORIZATION"
    else:
        status = "AUTHORIZED_CPU_RESEARCH_ONLY"
    return TrainingProposal(
        proposal_id=proposal_id,
        target_model_id=target_model_id,
        dataset_id=dataset_id,
        feature_contract=feature_contract,
        trigger_reason=trigger_reason,
        quality_status=quality_status,
        resource_eligible=eligible,
        auto_started=False,
        operator_authorized=operator_authorized,
        status=status,
    )


def run_incremental_learning_experiment(seed: int = 42, n_batches: int = 5, batch_size: int = 60) -> dict[str, Any]:
    """Bounded offline incremental learning (SGDRegressor) with predict-before-update & forgetting check."""
    rng = np.random.default_rng(seed)
    n_feat = 8
    w_task1 = rng.normal(0.0, 1.0, size=n_feat)
    w_task2 = w_task1 + rng.normal(0.0, 0.8, size=n_feat)  # shifted regime

    # Fixed holdout for Task 1 (measures catastrophic forgetting!)
    X_t1_hold = rng.normal(0.0, 1.0, size=(80, n_feat))
    y_t1_hold = X_t1_hold @ w_task1 + rng.normal(0.0, 0.1, size=80)

    model = SGDRegressor(learning_rate="constant", eta0=0.02, random_state=seed)
    frozen_model = SGDRegressor(learning_rate="constant", eta0=0.02, random_state=seed)

    pre_update_maes: list[float] = []
    t1_retention_maes: list[float] = []
    lineage: list[dict[str, Any]] = []
    checkpoint: dict[str, Any] = {}

    for b in range(n_batches):
        w_cur = w_task1 if b < 3 else w_task2
        Xb = rng.normal(0.0, 1.0, size=(batch_size, n_feat))
        yb = Xb @ w_cur + rng.normal(0.0, 0.1, size=batch_size)
        if b > 0:
            pred = model.predict(Xb)
            pre_update_maes.append(round(float(np.mean(np.abs(pred - yb))), 4))
        model.partial_fit(Xb, yb)
        if b == 0:
            frozen_model.partial_fit(Xb, yb)
        ret_mae = float(np.mean(np.abs(model.predict(X_t1_hold) - y_t1_hold)))
        t1_retention_maes.append(round(ret_mae, 4))
        lineage.append({"batch": b, "regime": "task1" if b < 3 else "task2_shifted", "rows": batch_size})
        if b == 2:
            # Save resumable/rollback checkpoint after Task 1
            checkpoint = {"coef": model.coef_.copy(), "intercept": model.intercept_.copy(), "batch": b}

    frozen_mae_t1 = float(np.mean(np.abs(frozen_model.predict(X_t1_hold) - y_t1_hold)))
    forgetting_delta = round(t1_retention_maes[-1] - t1_retention_maes[2], 4)
    return {
        "algorithm": "SGDRegressor_partial_fit",
        "evidence_class": "SYNTHETIC_BENCHMARK",
        "seed": seed,
        "batches": n_batches,
        "predict_before_update_maes": pre_update_maes,
        "task1_retention_maes": t1_retention_maes,
        "frozen_baseline_task1_mae": round(frozen_mae_t1, 4),
        "forgetting_delta_mae": forgetting_delta,
        "checkpoint_batch": checkpoint.get("batch"),
        "batch_lineage": lineage,
        "protected_model_modified": False,
    }


def run_federated_simulation(client_counts: tuple[int, ...] = (3, 5, 10), rounds: int = 5, seed: int = 42) -> list[dict[str, Any]]:
    """Local-only CPU simulated FedAvg (no network, no DP/secure-agg claims!)."""
    rng = np.random.default_rng(seed)
    n_feat = 6
    true_w = rng.normal(0.0, 1.0, size=n_feat)
    X_test = rng.normal(0.0, 1.0, size=(120, n_feat))
    y_test = X_test @ true_w + rng.normal(0.0, 0.1, size=120)

    results: list[dict[str, Any]] = []
    for k in client_counts:
        # Unequal, non-IID client splits
        sizes = [int(60 + (i % 3) * 40) for i in range(k)]
        clients = []
        all_X, all_y = [], []
        for i, sz in enumerate(sizes):
            shift = (i - k / 2.0) * 0.35
            Xi = rng.normal(shift, 1.0, size=(sz, n_feat))
            yi = Xi @ true_w + rng.normal(0.0, 0.1, size=sz)
            clients.append((Xi, yi))
            all_X.append(Xi)
            all_y.append(yi)
        Xc = np.vstack(all_X)
        yc = np.concatenate(all_y)
        cent = SGDRegressor(learning_rate="constant", eta0=0.02, max_iter=1, random_state=seed)
        for _ in range(rounds):
            cent.partial_fit(Xc, yc)
        cent_mae = float(np.mean(np.abs(cent.predict(X_test) - y_test)))

        # FedAvg with 1 simulated client dropout on round 2
        global_w = np.zeros(n_feat, dtype=np.float64)
        global_b = 0.0
        local_maes: list[float] = []
        dropped = 0
        for r in range(rounds):
            upd_w = []
            upd_b = []
            upd_n = []
            for i, (Xi, yi) in enumerate(clients):
                if r == 2 and i == k - 1:
                    dropped += 1
                    continue
                m = SGDRegressor(learning_rate="constant", eta0=0.02, random_state=seed + r)
                m.coef_ = global_w.copy()
                m.intercept_ = np.array([global_b], dtype=np.float64)
                m.partial_fit(Xi, yi)
                upd_w.append(m.coef_.copy())
                upd_b.append(float(m.intercept_[0]))
                upd_n.append(len(yi))
                if r == rounds - 1:
                    local_maes.append(float(np.mean(np.abs(m.predict(X_test) - y_test))))
            tot_n = sum(upd_n)
            global_w = sum(w * (n / tot_n) for w, n in zip(upd_w, upd_n))
            global_b = sum(b * (n / tot_n) for b, n in zip(upd_b, upd_n))

        fed_mae = float(np.mean(np.abs(X_test @ global_w + global_b - y_test)))
        comm_bytes_est = rounds * k * (n_feat + 1) * 8 * 2
        results.append({
            "label": "LOCAL_FEDERATED_RESEARCH_SIMULATION",
            "clients": k,
            "rounds": rounds,
            "unequal_sizes": sizes,
            "simulated_dropouts": dropped,
            "centralized_mae": round(cent_mae, 4),
            "fedavg_mae": round(fed_mae, 4),
            "mean_local_mae": round(float(np.mean(local_maes)), 4) if local_maes else None,
            "comm_volume_bytes_est": comm_bytes_est,
            "privacy_preserved_claimed": False,
            "differential_privacy": False,
            "external_network_used": False,
        })
    return results


def audit_intervention_and_recovery_datasets() -> dict[str, Any]:
    """Read-only audit of 08_defensive_intervention & 09_recovery_outcome."""
    d8 = DATASET_ROOT / "08_defensive_intervention"
    d9 = DATASET_ROOT / "09_recovery_outcome"

    def scan(root: Path) -> dict[str, Any]:
        files = []
        total_lines = 0
        if root.exists():
            for f in sorted(root.rglob("*.jsonl")):
                lines = sum(1 for ln in f.open("r", encoding="utf-8", errors="replace") if ln.strip())
                total_lines += lines
                files.append({"file": str(f.relative_to(root)), "rows": lines, "bytes": f.stat().st_size})
        return {"exists": root.exists(), "jsonl_files": len(files), "total_rows": total_lines, "files": files}

    s8 = scan(d8)
    s9 = scan(d9)
    return {
        "defensive_intervention": s8,
        "recovery_outcome": s9,
        "real_world_operational_interventions": 0,
        "evidence_warning": "Existing rows are controlled fixtures & synthetic simulations (zero real-world operational interventions).",
        "action_conditioned_status": "INSUFFICIENT_INTERVENTION_EVIDENCE",
        "causal_effectiveness_claimed": False,
    }


def evaluate_promotion_policy(
    *,
    model_id: str,
    checksum_valid: bool,
    feature_contract_valid: bool,
    lineage_complete: bool,
    improvement_vs_persistence_pct: float | None,
    calibration_checked: bool,
    guardian_approved: bool,
    human_reviewed: bool,
    operator: str = "unauthenticated",
    target_scope: str = "RESEARCH_ONLY",
) -> PromotionDecision:
    """Enforce strict research-only promotion; PRODUCTION_PROMOTION_ENABLED=False always blocks prod."""
    passed: list[str] = []
    failed: list[str] = []
    for name, ok in [
        ("checksum_valid", checksum_valid),
        ("feature_contract_valid", feature_contract_valid),
        ("lineage_complete", lineage_complete),
        ("calibration_checked", calibration_checked),
        ("guardian_approved", guardian_approved),
        ("human_reviewed", human_reviewed),
    ]:
        (passed if ok else failed).append(name)
    if target_scope.upper() != "RESEARCH_ONLY" or PRODUCTION_PROMOTION_ENABLED:
        failed.append("production_promotion_disabled")
        return PromotionDecision(
            decision_id=f"prm_{hashlib.sha256(f'{model_id}:{time.time()}'.encode()).hexdigest()[:10]}",
            model_id=model_id,
            from_state=PromotionState.EVALUATED,
            to_state=PromotionState.REJECTED,
            target_scope=target_scope,
            production_promotion_blocked=True,
            checks_passed=passed,
            checks_failed=failed,
            operator=operator,
            rationale="PRODUCTION_PROMOTION_ENABLED=False; operational model replacement forbidden.",
        )
    if failed:
        return PromotionDecision(
            decision_id=f"prm_{hashlib.sha256(f'{model_id}:{time.time()}'.encode()).hexdigest()[:10]}",
            model_id=model_id,
            from_state=PromotionState.EVALUATED,
            to_state=PromotionState.REVIEW_REQUIRED,
            target_scope="RESEARCH_ONLY",
            production_promotion_blocked=True,
            checks_passed=passed,
            checks_failed=failed,
            operator=operator,
            rationale=f"Missing promotion prerequisites: {', '.join(failed)}",
        )
    meets_target = improvement_vs_persistence_pct is not None and improvement_vs_persistence_pct >= RESEARCH_IMPROVEMENT_TARGET_PCT
    to_state = PromotionState.RESEARCH_CHAMPION if meets_target else PromotionState.APPROVED_FOR_RESEARCH
    return PromotionDecision(
        decision_id=f"prm_{hashlib.sha256(f'{model_id}:{time.time()}'.encode()).hexdigest()[:10]}",
        model_id=model_id,
        from_state=PromotionState.REVIEW_REQUIRED,
        to_state=to_state,
        target_scope="RESEARCH_ONLY",
        production_promotion_blocked=True,
        checks_passed=passed,
        checks_failed=[],
        operator=operator,
        rationale=f"Research-only promotion approved (meets_20pct_target={meets_target}).",
        rollback_ref="prev_research_pointer_v1",
    )


def get_canonical_agents_count() -> int:
    """Reuse canonical CyberHeal 14-role registry (zero duplicate agents, no silent fallback)."""
    from shield_rca.v3.cyberheal_orchestration.agent_registry import get_canonical_agent_inventory
    return len(get_canonical_agent_inventory())


def build_model_card(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "model_id": entry.get("model_id"),
        "version": entry.get("model_version"),
        "architecture": entry.get("architecture"),
        "task": entry.get("task"),
        "feature_contract": entry.get("feature_contract"),
        "artifact_sha256": entry.get("artifact_sha256"),
        "lifecycle": entry.get("lifecycle"),
        "deployment_classification": entry.get("deployment_classification", "RESEARCH_ONLY"),
        "intended_use": "Defensive research & offline evaluation ONLY.",
        "prohibited_use": "Autonomous production remediation or unreviewed host execution.",
        "safety_invariants": {
            "SAFE_MODE": True,
            "AUTO_RETRAIN_ENABLED": False,
            "PRODUCTION_PROMOTION_ENABLED": False,
            "HOST_DISABLED": True,
        },
    }
