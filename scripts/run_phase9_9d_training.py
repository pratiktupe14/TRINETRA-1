"""TRINETRA v3.0 Phase 9.9D — Reproducible Multi-Horizon Neural World Model Training & Comparison.

Executes 18 real PyTorch runs (6 architectures x 3 seeds: 42, 101, 202) on CPU
(GPU gate strictly enforced: C: 8.70 GB < 15.0 GB, RAM 3.56 GB < 4.0 GB -> BLOCKED_RESOURCE).
Compares identically against B0_Persistence AND B6_RidgeResidual at K=1,3,5,10,
runs TCN MAE vs Huber vs MSE ablation, causality perturbation tests, reload checks,
cancel/resume verification, feature-group attribution, and external CSE-CIC-IDS2018 eval.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from shield_rca.network_state.state_schema import (
    GROUP_CONTINUOUS,
    GROUP_ENDPOINT_DERIVED,
    GROUP_MACRO_INDICATORS,
    GROUP_SHAPE,
    GROUP_TCP_FLAGS,
)
from shield_rca.v3.predictive_world_model.forecasting import (
    compute_forecast_metrics,
    fit_eval_ridge_forecast,
)
from shield_rca.v3.predictive_world_model.neural_world_models import (
    ALL_WM_ARCHS,
    DEFAULT_HORIZONS,
    WMTrainConfig,
    build_multi_horizon_arrays,
    predict_wm_checkpoint,
    train_wm_model,
    verify_fresh_reload_wm,
    verify_future_perturbation_causality,
)
from shield_rca.v3.predictive_world_model.temporal_engine import (
    apply_frozen_scaler,
    fit_train_only_scaler,
)

MAT_ROOT = Path(r"D:\TRINETRA\phase6_2_materialized")
OUT_ROOT = Path(r"D:\TRINETRA\research\v3\phase9_9\phase9_9D")
SEEDS = (42, 101, 202)
CTX = 8
HORIZONS = DEFAULT_HORIZONS


def _load_slice(sd: Path, dim: int, st: int, en: int) -> np.ndarray:
    cp = json.loads((sd / "checkpoint.json").read_text(encoding="utf-8"))
    arr = np.memmap(sd / "states.f32.mmap", dtype=np.float32, mode="r", shape=(int(cp["capacity_rows"]), dim))
    return np.array(arr[st:en], dtype=np.float32, copy=True)


def _group_slices() -> dict[str, tuple[int, int]]:
    c1 = len(GROUP_CONTINUOUS) * 5       # 150
    c2 = c1 + len(GROUP_TCP_FLAGS) * 4   # 198
    c3 = c2 + len(GROUP_SHAPE) * 2       # 264
    c4 = c3 + len(GROUP_ENDPOINT_DERIVED)  # 270
    c5 = c4 + len(GROUP_MACRO_INDICATORS)  # 280
    return {
        "CONTINUOUS_TRAFFIC": (0, c1),
        "TCP_FLAGS": (c1, c2),
        "SHAPE_DISTRIBUTION": (c2, c3),
        "ENDPOINT_DERIVED": (c3, c4),
        "MACRO_INDICATORS": (c4, c5),
    }


def _agg(vals: list[float]) -> dict[str, float]:
    a = np.asarray(vals, dtype=np.float64)
    sd = float(np.std(a, ddof=1)) if len(a) > 1 else 0.0
    ci = 1.96 * sd / np.sqrt(len(a)) if len(a) > 1 else 0.0
    return {"mean": round(float(np.mean(a)), 6), "std": round(sd, 6), "min": round(float(np.min(a)), 6), "max": round(float(np.max(a)), 6), "ci95_half": round(ci, 6)}


def main() -> None:
    t_all = time.perf_counter()
    for sub in ("configs", "manifests", "scalers", "checkpoints", "training_history", "evaluation", "comparison", "benchmarks", "logs", "temporary"):
        (OUT_ROOT / sub).mkdir(parents=True, exist_ok=True)

    vm = psutil.virtual_memory()
    hw_snap = {
        "ram_avail_gb": round(vm.available / 1024**3, 2),
        "ram_total_gb": round(vm.total / 1024**3, 2),
        "c_free_gb": round(shutil.disk_usage("C:\\").free / 1024**3, 2),
        "d_free_gb": round(shutil.disk_usage("D:\\").free / 1024**3, 2),
        "gpu_training_gate": "BLOCKED_RESOURCE" if (shutil.disk_usage("C:\\").free / 1024**3 < 15.0 or vm.available / 1024**3 < 4.0) else "READY_GPU",
    }
    print("[HW]", hw_snap)

    # 1. Load exact Phase 9.9C reproducibility benchmark split (Monday -> Tuesday -> Wednesday)
    s_a = MAT_ROOT / "stage_a_cic2017_280d"
    cp_a = json.loads((s_a / "checkpoint.json").read_text(encoding="utf-8"))
    mon = next(s for s in cp_a["sessions"] if s["session_id"] == "CIC17_Monday-WorkingHours")
    tue = next(s for s in cp_a["sessions"] if s["session_id"] == "CIC17_Tuesday-WorkingHours")
    wed = next(s for s in cp_a["sessions"] if s["session_id"] == "CIC17_Wednesday-workingHours")

    X_tr_raw = _load_slice(s_a, 280, mon["start_row"], mon["start_row"] + 6000)
    X_va_raw = _load_slice(s_a, 280, tue["start_row"], tue["start_row"] + 3000)
    X_te_raw = _load_slice(s_a, 280, wed["start_row"], wed["start_row"] + 3000)
    scaler, scaler_meta = fit_train_only_scaler(X_tr_raw, method="robust", clip_abs=10.0)
    joblib.dump(scaler, str(OUT_ROOT / "scalers" / "cic17_280d_robust_p99d.joblib"))
    X_tr, X_va, X_te = apply_frozen_scaler(scaler, X_tr_raw), apply_frozen_scaler(scaler, X_va_raw), apply_frozen_scaler(scaler, X_te_raw)

    # External CSE-CIC-IDS2018 (frozen Monday-2017 scaler!)
    s_b = MAT_ROOT / "stage_b_cse2018_30sbins_280d"
    cp_b = json.loads((s_b / "checkpoint.json").read_text(encoding="utf-8"))
    cse_s = next(s for s in cp_b["sessions"] if s["session_id"] == "CSE18_Wednesday-14-02-2018")
    X_cse = apply_frozen_scaler(scaler, _load_slice(s_b, 280, cse_s["start_row"], cse_s["end_row"]))

    # Training-derived valid feature mask (non-constant columns only!) & MASE denominator
    valid_mask = (np.std(X_tr, axis=0) >= 1e-8).astype(np.float32)
    train_naive_mae = float(np.mean(np.abs(X_tr[1:] - X_tr[:-1])))
    print(f"[DATA] train={len(X_tr)} val={len(X_va)} test={len(X_te)} cse18={len(X_cse)} valid_dims={int(valid_mask.sum())}/280 train_naive_mae={train_naive_mae:.6f}")

    # 2. Align identical target population across ALL baselines & neural models!
    _, te_y_all, te_last_all = build_multi_horizon_arrays(X_te, context_len=CTX, horizons=HORIZONS)
    _, cse_y_all, cse_last_all = build_multi_horizon_arrays(X_cse, context_len=CTX, horizons=HORIZONS)

    baseline_rows: list[dict[str, Any]] = []
    ridge_preds_by_h: dict[int, np.ndarray] = {}
    ridge_cse_by_h: dict[int, np.ndarray] = {}
    for hi, h in enumerate(HORIZONS):
        b0_m = compute_forecast_metrics(te_y_all[:, hi, :], te_last_all, te_last_all, train_naive_mae=train_naive_mae)
        baseline_rows.append({"model": "B0_Persistence", "horizon": h, **b0_m})
        rf = fit_eval_ridge_forecast(X_tr, X_va, X_te, horizon=h, residual=True)
        # Slice Ridge predictions strictly to the IDENTICAL issuance indices [CTX-1 .. len-max(H)-1]
        st_idx = CTX - 1
        en_idx = len(X_te) - max(HORIZONS)
        r_pred_aligned = rf["pred_test"][st_idx:en_idx]
        ridge_preds_by_h[h] = r_pred_aligned
        rm = compute_forecast_metrics(te_y_all[:, hi, :], r_pred_aligned, te_last_all, train_naive_mae=train_naive_mae)
        baseline_rows.append({"model": "B6_RidgeResidual", "horizon": h, "selected_alpha": rf["selected_alpha"], **rm})
        # External CSE18
        st_c, en_c = CTX - 1, len(X_cse) - max(HORIZONS)
        r_cse_pred = X_cse[st_c:en_c] + rf["model"].predict(X_cse[st_c:en_c])
        ridge_cse_by_h[h] = r_cse_pred
        print(f"[BASE] K={h:<2} | B0_MAE={b0_m['mae']:.6f} | RidgeRes_MAE={rm['mae']:.6f} ({rm['improvement_vs_persistence_mae_pct']:+.2f}%)")

    # 3. Train ALL 6 Neural World Model architectures x 3 independent seeds (18 genuine PyTorch runs!)
    runs: list[dict[str, Any]] = []
    by_arch: dict[str, list[dict[str, Any]]] = {a: [] for a in ALL_WM_ARCHS}
    reload_checks: dict[str, Any] = {}
    causality_checks: dict[str, Any] = {}
    group_attr_best: list[dict[str, Any]] = []
    best_k1_model_name = "B6_RidgeResidual"
    best_k1_mae = baseline_rows[1]["mae"]
    best_k1_preds = None

    for arch in ALL_WM_ARCHS:
        causality_checks[arch] = verify_future_perturbation_causality(arch, input_dim=280, seq_len=CTX)
        for seed in SEEDS:
            cfg = WMTrainConfig(
                arch=arch, input_dim=280, hidden_dim=48, context_len=CTX, horizons=HORIZONS,
                batch_size=32, max_epochs=12, lr=1.5e-3, patience=4, loss_type="huber",
                residual=True, seed=seed, device="cpu", dataset_id="CIC17_280D_MON_TUE_WED",
            )
            res = train_wm_model(cfg, X_tr[:4000], X_va[:2000], output_dir=OUT_ROOT / "checkpoints", valid_mask=valid_mask)
            ckp = Path(res["checkpoint_path"])
            preds_te, y_te, last_te = predict_wm_checkpoint(ckp, X_te)
            preds_cse, y_cse, last_cse = predict_wm_checkpoint(ckp, X_cse)

            h_metrics = []
            for hi, h in enumerate(HORIZONS):
                m_te = compute_forecast_metrics(y_te[:, hi, :], preds_te[:, hi, :], last_te, train_naive_mae=train_naive_mae)
                r_mae = float(np.mean(np.abs(y_te[:, hi, :] - ridge_preds_by_h[h])))
                m_te["vs_ridge_mae_pct"] = round(100.0 * (r_mae - m_te["mae"]) / max(r_mae, 1e-12), 2)
                m_cse = compute_forecast_metrics(y_cse[:, hi, :], preds_cse[:, hi, :], last_cse, train_naive_mae=train_naive_mae)
                m_te["cse18_mae"] = m_cse["mae"]
                m_te["cse18_persist_mae"] = m_cse["persistence_mae"]
                m_te["cse18_imp_pct"] = m_cse["improvement_vs_persistence_mae_pct"]
                m_te["horizon"] = h
                h_metrics.append(m_te)
                if h == 1 and m_te["mae"] < best_k1_mae:
                    best_k1_mae = m_te["mae"]
                    best_k1_model_name = f"{arch}_s{seed}"
                    best_k1_preds = preds_te[:, 0, :]

            res["horizon_metrics"] = h_metrics
            if seed == 42:
                reload_checks[arch] = verify_fresh_reload_wm(ckp, X_te[:32], temp_dir=OUT_ROOT / "temporary")
                res["reload_check"] = reload_checks[arch]
                if arch == "WM_N2_GRU":
                    for gname, (gst, gen) in _group_slices().items():
                        gm = float(np.mean(np.abs(y_te[:, 0, gst:gen] - preds_te[:, 0, gst:gen])))
                        gp = float(np.mean(np.abs(y_te[:, 0, gst:gen] - last_te[:, gst:gen])))
                        group_attr_best.append({"group": gname, "dims": gen - gst, "mae": round(gm, 6), "persist_mae": round(gp, 6), "imp_pct": round(100.0 * (gp - gm) / max(gp, 1e-12), 2)})

            runs.append(res)
            by_arch[arch].append(res)
            print(f"[TRAIN] {arch} s={seed} | ep={res['epochs_completed']} best={res['best_epoch']} dW={res['param_delta_l2']:.2f} "
                  f"K1={h_metrics[0]['mae']:.4f} ({h_metrics[0]['improvement_vs_persistence_mae_pct']:+.2f}%) "
                  f"K10={h_metrics[3]['mae']:.4f} ({h_metrics[3]['improvement_vs_persistence_mae_pct']:+.2f}%) "
                  f"CSE18_K1={h_metrics[0]['cse18_mae']:.4f} ({res['duration_ms']:.0f}ms)")

    # 4. Controlled TCN Loss Ablation (MAE vs Huber vs MSE, seed 42)
    tcn_ablation = []
    for ltype in ("mae", "huber", "mse"):
        ar = train_wm_model(
            WMTrainConfig(arch="WM_N5_CAUSAL_TCN", input_dim=280, hidden_dim=48, context_len=CTX, horizons=HORIZONS, max_epochs=8, loss_type=ltype, seed=42),
            X_tr[:3000], X_va[:1500], output_dir=OUT_ROOT / "checkpoints" / "ablation", valid_mask=valid_mask,
        )
        p_ab, y_ab, l_ab = predict_wm_checkpoint(Path(ar["checkpoint_path"]), X_te)
        m1 = compute_forecast_metrics(y_ab[:, 0, :], p_ab[:, 0, :], l_ab, train_naive_mae=train_naive_mae)
        tcn_ablation.append({"loss_type": ltype, "k1_mae": m1["mae"], "k1_rmse": m1["rmse"], "vs_persist_mae_pct": m1["improvement_vs_persistence_mae_pct"], "vs_persist_rmse_pct": m1["improvement_vs_persistence_rmse_pct"], "duration_ms": ar["duration_ms"]})
        print(f"[TCN ABLATION] loss={ltype} | K1 MAE={m1['mae']:.4f} ({m1['improvement_vs_persistence_mae_pct']:+.2f}%) | RMSE={m1['rmse']:.4f} ({m1['improvement_vs_persistence_rmse_pct']:+.2f}%)")

    # 5. Multi-seed summary per architecture & horizon
    multi_seed_summary: dict[str, Any] = {}
    for arch, aruns in by_arch.items():
        hs = {}
        for hi, h in enumerate(HORIZONS):
            hs[f"K{h}"] = {
                "mae": _agg([r["horizon_metrics"][hi]["mae"] for r in aruns]),
                "rmse": _agg([r["horizon_metrics"][hi]["rmse"] for r in aruns]),
                "imp_vs_persist_mae_pct": _agg([r["horizon_metrics"][hi]["improvement_vs_persistence_mae_pct"] for r in aruns]),
                "imp_vs_ridge_mae_pct": _agg([r["horizon_metrics"][hi]["vs_ridge_mae_pct"] for r in aruns]),
                "cse18_mae": _agg([r["horizon_metrics"][hi]["cse18_mae"] for r in aruns]),
            }
        multi_seed_summary[arch] = {
            "n_seeds": len(aruns), "param_count": aruns[0]["param_count"],
            "mean_duration_ms": round(float(np.mean([r["duration_ms"] for r in aruns])), 1),
            "all_params_changed": all(r["param_changed"] for r in aruns),
            "horizons": hs,
        }

    # 6. Cancellation & Resume verification (small fixture)
    ev_c = threading.Event(); ev_c.set()
    c_res = train_wm_model(WMTrainConfig(arch="WM_N1_RESIDUAL_MLP", input_dim=280, hidden_dim=32, max_epochs=4), X_tr[:200], X_va[:100], output_dir=OUT_ROOT / "temporary" / "cancel", cancel_event=ev_c)
    ev_s = threading.Event()
    p_res = train_wm_model(WMTrainConfig(arch="WM_N1_RESIDUAL_MLP", input_dim=280, hidden_dim=32, max_epochs=4, patience=10), X_tr[:200], X_va[:100], output_dir=OUT_ROOT / "temporary" / "resume", cancel_event=ev_s, epoch_callback=lambda i: ev_s.set() if i["epoch"] >= 2 else None)
    r_res = train_wm_model(WMTrainConfig(arch="WM_N1_RESIDUAL_MLP", input_dim=280, hidden_dim=32, max_epochs=4, patience=10), X_tr[:200], X_va[:100], output_dir=OUT_ROOT / "temporary" / "resume", resume_from=Path(p_res["resume_state_path"]))

    # 7. Scientific target evaluation (>=20% vs persistence)
    strongest_by_h = {}
    for hi, h in enumerate(HORIZONS):
        b0 = next(b for b in baseline_rows if b["model"] == "B0_Persistence" and b["horizon"] == h)
        br = next(b for b in baseline_rows if b["model"] == "B6_RidgeResidual" and b["horizon"] == h)
        cands = [("B6_RidgeResidual", br["mae"], br["improvement_vs_persistence_mae_pct"])]
        for a, s in multi_seed_summary.items():
            cands.append((a, s["horizons"][f"K{h}"]["mae"]["mean"], s["horizons"][f"K{h}"]["imp_vs_persist_mae_pct"]["mean"]))
        cands.sort(key=lambda x: x[1])
        win_name, win_mae, win_imp = cands[0]
        status = "TARGET_EXCEEDED" if win_imp >= 20.0 else ("PARTIAL_IMPROVEMENT" if win_imp > 0.0 else "NO_IMPROVEMENT")
        strongest_by_h[f"K{h}"] = {"winner": win_name, "mae": win_mae, "b0_mae": b0["mae"], "ridge_mae": br["mae"], "imp_vs_persist_pct": win_imp, "target_status": status}
        print(f"[WINNER] K={h:<2} -> {win_name} MAE={win_mae:.4f} ({win_imp:+.2f}% vs persist) | {status}")

    summary = {
        "phase": "9.9D",
        "hardware": hw_snap,
        "scaler_meta": scaler_meta,
        "valid_dims_count": int(valid_mask.sum()),
        "train_naive_mae": round(train_naive_mae, 6),
        "baselines_aligned": baseline_rows,
        "neural_runs": runs,
        "multi_seed_summary": multi_seed_summary,
        "tcn_loss_ablation": tcn_ablation,
        "reload_checks_seed42": reload_checks,
        "causality_checks": causality_checks,
        "feature_group_attribution_gru_k1": group_attr_best,
        "strongest_by_horizon": strongest_by_h,
        "cancel_test": {"status": c_res["status"], "epochs": c_res["epochs_completed"]},
        "resume_test": {"partial_ep": p_res["epochs_completed"], "resumed_status": r_res["status"], "resumed_ep": r_res["epochs_completed"]},
        "total_duration_ms": round((time.perf_counter() - t_all) * 1000, 2),
        "peak_rss_mb": round(psutil.Process(os.getpid()).memory_info().rss / (1024**2), 2),
        "gpu_used": False,
    }
    out_p = OUT_ROOT / "manifests" / "phase9_9d_results.json"
    out_p.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    Path(r"C:\Users\prati\.gemini\antigravity\brain\417dad7f-df6b-46c9-917d-3cbc8539d668\scratch\phase9_9d_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[DONE] Phase 9.9D complete in {summary['total_duration_ms']}ms | RSS={summary['peak_rss_mb']}MB")


if __name__ == "__main__":
    main()
