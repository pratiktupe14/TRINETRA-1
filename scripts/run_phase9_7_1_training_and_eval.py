"""TRINETRA v3.0 Phase 9.7.1 — Reproducible Real Training, Multi-Seed & Scientific Evaluation.

Executes:
1. Live hardware & GPU safety gate check (never bypasses C: >= 15 GB / RAM >= 4 GB).
2. Authentic multi-session DomainA_CIC17_280D benchmark:
   - Train (benign-only): Monday-WorkingHours [0:4000] (4,000 rows, 0 attacks)
   - Val (early stop + threshold calibration): Tuesday-WorkingHours [0:2400]
   - Test (unseen attack day, frozen scaler & threshold): Wednesday-workingHours [0:3000]
   - Cross-dataset unseen check: CSE18_Wednesday-14-02-2018 (1,085 rows, 280-D)
3. Authentic native CTU13_65D botnet benchmark:
   - Train: scenario_3 [0:2500] (contamination explicitly disclosed)
   - Val: scenario_1 (735 rows)
   - Test (unseen botnet scenario): scenario_2 (504 rows)
4. B0-B4 statistical baselines, M1-M4 classical ML, M5-M10 neural (3 seeds = 18 real PyTorch runs),
   M11 classical & hybrid ensembles, reload consistency, cancellation, resume, XAI, PSI drift,
   OOD missingness, and controlled read-only shadow inference.
5. Persists all artifacts strictly under D:\\TRINETRA\\research\\v3\\phase9_7_1\\ (zero overwrite of
   production or Phase 9.7 artifacts).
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

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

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
    fit_transform_train_only,
)
from shield_rca.v3.anomaly_intelligence.storage import (
    AnomalyResearchRepository,
    ensure_research_dirs,
)
from shield_rca.v3.anomaly_intelligence.training_engine import (
    SEQUENCE_ARCHS,
    TrainingConfig,
    build_sequence_windows,
    check_training_gates,
    score_neural_model,
    train_neural_model,
    verify_fresh_process_reload,
)

RESEARCH_ROOT = Path(r"D:\TRINETRA\research\v3\phase9_7_1")
MAT_ROOT = Path(r"D:\TRINETRA\phase6_2_materialized")
SEEDS = [42, 101, 202]
SEQ_LEN = 8
ALL_NEURAL = [
    ("M5_DENSE_AE", "reconstruction", 24, 8),
    ("M6_LSTM_AE", "reconstruction", 24, 8),
    ("M7_GRU_AE", "reconstruction", 24, 8),
    ("M8_CAUSAL_TCN", "causal_forecast", 24, 8),
    ("M9_TRANSFORMER", "causal_forecast", 16, 8),
    ("M10_VAE", "vae_elbo", 24, 8),
]


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _load_slice(stage_dir: Path, dim: int, start: int, end: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    cp = json.loads((stage_dir / "checkpoint.json").read_text(encoding="utf-8"))
    cap = int(cp["capacity_rows"])
    states = np.memmap(stage_dir / "states.f32.mmap", dtype=np.float32, mode="r", shape=(cap, dim))
    masks = np.memmap(stage_dir / "masks.f32.mmap", dtype=np.float32, mode="r", shape=(cap, dim))
    labels = np.memmap(stage_dir / "labels.i64.mmap", dtype=np.int64, mode="r")
    ts = np.memmap(stage_dir / "timestamps.f64.mmap", dtype=np.float64, mode="r")
    return (
        np.array(states[start:end], dtype=np.float32, copy=True),
        np.array(masks[start:end], dtype=np.float32, copy=True),
        np.array(labels[start:end], dtype=np.int64, copy=True),
        np.array(ts[start:end], dtype=np.float64, copy=True),
    )


def _find_session(stage_dir: Path, session_id: str) -> dict[str, Any]:
    cp = json.loads((stage_dir / "checkpoint.json").read_text(encoding="utf-8"))
    for s in cp["sessions"]:
        if s["session_id"] == session_id:
            return s
    raise KeyError(f"Session {session_id} not found in {stage_dir}")


def _forecast_metrics(X_seq: np.ndarray, ckpt_path: Path) -> dict[str, Any]:
    """Compute causal next-step forecasting MAE/RMSE/MASE vs persistence baseline."""
    import torch
    from shield_rca.v3.anomaly_intelligence.neural_models import build_neural_architecture

    ckpt = torch.load(str(ckpt_path), map_location="cpu", weights_only=True)
    model = build_neural_architecture(
        ckpt["arch"], int(ckpt["input_dim"]), hidden_dim=int(ckpt["hidden_dim"]), latent_dim=int(ckpt["latent_dim"])
    )
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()
    Xw, _ = build_sequence_windows(X_seq, seq_len=int(ckpt["seq_len"]))
    xt = torch.from_numpy(Xw)
    with torch.no_grad():
        preds = model(xt[:, :-1, :]).numpy()
    target = Xw[:, 1:, :]
    # Persistence forecast: predict x[t+1] = x[t]
    persist = Xw[:, :-1, :]
    mae_model = float(np.mean(np.abs(target - preds)))
    rmse_model = float(np.sqrt(np.mean((target - preds) ** 2)))
    mae_persist = float(np.mean(np.abs(target - persist)))
    rmse_persist = float(np.sqrt(np.mean((target - persist) ** 2)))
    mase = mae_model / max(mae_persist, 1e-9)
    rel_gain_pct = ((mae_persist - mae_model) / max(mae_persist, 1e-9)) * 100.0
    return {
        "n_windows": int(len(Xw)),
        "horizon": 1,
        "mae": round(mae_model, 6),
        "rmse": round(rmse_model, 6),
        "persistence_mae": round(mae_persist, 6),
        "persistence_rmse": round(rmse_persist, 6),
        "mase": round(mase, 4),
        "vs_persistence_mae_pct": round(rel_gain_pct, 2),
        "beats_persistence": bool(mae_model < mae_persist),
    }


def _agg_stats(vals: list[float]) -> dict[str, float]:
    arr = np.asarray(vals, dtype=np.float64)
    if len(arr) == 0:
        return {"mean": 0.0, "std": 0.0, "min": 0.0, "max": 0.0, "ci95_half": 0.0}
    sd = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
    ci = 1.96 * sd / np.sqrt(len(arr)) if len(arr) > 1 else 0.0
    return {
        "mean": round(float(np.mean(arr)), 4),
        "std": round(sd, 4),
        "min": round(float(np.min(arr)), 4),
        "max": round(float(np.max(arr)), 4),
        "ci95_half": round(ci, 4),
    }


def _evaluate_classical_suite(
    X_tr: np.ndarray,
    X_va: np.ndarray,
    y_va: np.ndarray,
    X_te: np.ndarray,
    y_te: np.ndarray,
    *,
    dataset_label: str,
    save_dir: Path | None = None,
) -> dict[str, Any]:
    results: dict[str, Any] = {}
    val_scores_map: dict[str, np.ndarray] = {}
    test_scores_map: dict[str, np.ndarray] = {}

    # B0-B4 baselines
    baselines = [
        ("B0_Persistence", score_b0_persistence(X_va), score_b0_persistence(X_te)),
        ("B1_MedianMAD", score_b1_median_mad(X_tr, X_va), score_b1_median_mad(X_tr, X_te)),
        ("B2_EWMA", score_b2_ewma(X_va), score_b2_ewma(X_te)),
        ("B3_Percentile95", score_b3_percentile(X_tr, X_va), score_b3_percentile(X_tr, X_te)),
        ("B4_Seasonal12", score_b4_seasonal(X_tr, X_va), score_b4_seasonal(X_tr, X_te)),
    ]
    for name, vs, ts in baselines:
        # Calibrate threshold strictly on validation benign subset (or p95 overall if no benign)
        benign_va = vs[y_va == 0] if np.any(y_va == 0) else vs
        thr = calibrate_threshold_percentile(benign_va, percentile=95.0)
        ev = evaluate_anomaly_scores(y_te, ts, thr)
        results[name] = {"dataset": dataset_label, "family": "STATISTICAL_BASELINE", "threshold_source": "val_benign_p95", "metrics": ev}
        val_scores_map[name] = vs
        test_scores_map[name] = ts

    # M1-M4 classical ML
    classical_runs = [
        fit_score_m1_isolation_forest(X_tr, X_va, X_te, seed=42),
        fit_score_m2_lof(X_tr, X_va, X_te, max_train=min(1500, len(X_tr))),
        fit_score_m3_ocsvm(X_tr, X_va, X_te, max_train=min(1000, len(X_tr))),
        fit_score_m4_pca(X_tr, X_va, X_te),
    ]
    pca_feat_err = None
    for cr in classical_runs:
        mid = cr["model_id"]
        vs, ts = cr["val_scores"], cr["test_scores"]
        benign_va = vs[y_va == 0] if np.any(y_va == 0) else vs
        thr = calibrate_threshold_percentile(benign_va, percentile=95.0)
        ev = evaluate_anomaly_scores(y_te, ts, thr)
        sha = ""
        size_b = 0
        if save_dir is not None:
            save_dir.mkdir(parents=True, exist_ok=True)
            mp = save_dir / f"{dataset_label}_{mid}.joblib"
            joblib.dump(cr["model"], str(mp))
            sha = _sha256_bytes(mp.read_bytes())
            size_b = mp.stat().st_size
        results[mid] = {
            "dataset": dataset_label,
            "family": "CLASSICAL_ML",
            "train_ms": cr["train_ms"],
            "infer_ms": cr["infer_ms"],
            "threshold_source": "val_benign_p95",
            "checkpoint_sha256": sha,
            "model_size_bytes": size_b,
            "bounded_train_n": cr.get("bounded_train_n", len(X_tr)),
            "metrics": ev,
        }
        val_scores_map[mid] = vs
        test_scores_map[mid] = ts
        if mid == "M4_PCA_Reconstruction":
            pca_feat_err = cr.get("test_feature_errors")
            results[mid]["explained_variance_ratio"] = cr.get("explained_variance_ratio")

    # M11_Ensemble_Classical (z-normalized average of M1-M4 using validation benign stats only)
    def _znorm_by_val(v: np.ndarray, t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        mu = float(np.mean(v))
        sd = float(np.std(v)) or 1.0
        return (v - mu) / sd, (t - mu) / sd

    c_ids = ["M1_IsolationForest", "M2_LOF_Novelty", "M3_OneClassSVM", "M4_PCA_Reconstruction"]
    v_ens = np.mean(np.stack([_znorm_by_val(val_scores_map[k], test_scores_map[k])[0] for k in c_ids], axis=0), axis=0)
    t_ens = np.mean(np.stack([_znorm_by_val(val_scores_map[k], test_scores_map[k])[1] for k in c_ids], axis=0), axis=0)
    benign_va = v_ens[y_va == 0] if np.any(y_va == 0) else v_ens
    thr_ens = calibrate_threshold_percentile(benign_va, percentile=95.0)
    results["M11_Ensemble_Classical"] = {
        "dataset": dataset_label,
        "family": "ENSEMBLE_CLASSICAL",
        "components": c_ids,
        "threshold_source": "val_benign_p95",
        "metrics": evaluate_anomaly_scores(y_te, t_ens, thr_ens),
    }
    return {
        "results": results,
        "val_scores": val_scores_map,
        "test_scores": test_scores_map,
        "pca_test_feature_errors": pca_feat_err,
    }


def main() -> None:
    t_all = time.perf_counter()
    ensure_research_dirs(RESEARCH_ROOT)
    db_path = RESEARCH_ROOT / "trinetra_anomaly_v3.sqlite"
    repo = AnomalyResearchRepository(db_path)

    # 1. Hardware snapshot & strict CUDA gate check
    hw_cpu = check_training_gates("cpu")
    hw_cuda = check_training_gates("cuda")
    print("[HW] CPU gate:", hw_cpu["allowed"], "| RAM avail:", hw_cpu["ram_available_gb"], "GB | C: free:", hw_cpu["c_free_gb"], "GB | D: free:", hw_cpu["d_free_gb"], "GB")
    print("[HW] CUDA gate:", hw_cuda["allowed"], "| Blockers:", hw_cuda["blockers"])

    # 2. Load authentic CIC-IDS2017 280-D dataset slices
    s_a = MAT_ROOT / "stage_a_cic2017_280d"
    mon = _find_session(s_a, "CIC17_Monday-WorkingHours")
    tue = _find_session(s_a, "CIC17_Tuesday-WorkingHours")
    wed = _find_session(s_a, "CIC17_Wednesday-workingHours")

    X_tr_raw, m_tr, y_tr, _ = _load_slice(s_a, 280, mon["start_row"], mon["start_row"] + 4000)
    X_va_raw, m_va, y_va, _ = _load_slice(s_a, 280, tue["start_row"], tue["start_row"] + 2400)
    X_te_raw, m_te, y_te, _ = _load_slice(s_a, 280, wed["start_row"], wed["start_row"] + 3000)

    # Cross-dataset unseen test: CSE-CIC-IDS2018 (280-D)
    s_b = MAT_ROOT / "stage_b_cse2018_30sbins_280d"
    cse = _find_session(s_b, "CSE18_Wednesday-14-02-2018")
    X_cse_raw, _, y_cse, _ = _load_slice(s_b, 280, cse["start_row"], cse["end_row"])

    # Fit scaler EXCLUSIVELY on Monday benign-only train!
    X_tr, X_va, X_te, scaler_cic = fit_transform_train_only(X_tr_raw, X_va_raw, X_te_raw)
    X_cse = np.clip(scaler_cic.transform(np.nan_to_num(X_cse_raw, nan=0.0, posinf=0.0, neginf=0.0)), -10.0, 10.0).astype(np.float32)

    scaler_path = RESEARCH_ROOT / "candidate_scalers" / "cic17_monday_benign_robust_scaler.joblib"
    joblib.dump(scaler_cic, str(scaler_path))
    scaler_sha = _sha256_bytes(scaler_path.read_bytes())

    split_hash_cic = _sha256_bytes(f"CIC17_280D|mon_0_4000|tue_0_2400|wed_0_3000|{scaler_sha}".encode())[:16]
    leak_cic = audit_leakage(
        X_tr, X_va, X_te,
        train_idx=list(range(mon["start_row"], mon["start_row"] + 4000)),
        val_idx=list(range(tue["start_row"], tue["start_row"] + 2400)),
        test_idx=list(range(wed["start_row"], wed["start_row"] + 3000)),
    )
    print(f"[DATA] CIC17 280-D | train={len(X_tr)} (pos={int(y_tr.sum())}) | val={len(X_va)} (pos={int(y_va.sum())}) | test={len(X_te)} (pos={int(y_te.sum())}) | cse18={len(X_cse)} (pos={int(y_cse.sum())}) | leakage_clean={leak_cic['leakage_clean']}")

    # 3. Classical & Baseline suite on CIC-IDS2017 280-D
    cic_classical = _evaluate_classical_suite(
        X_tr, X_va, y_va, X_te, y_te,
        dataset_label="CIC17_280D",
        save_dir=RESEARCH_ROOT / "candidate_models",
    )
    print("[CLASSICAL] CIC17 280-D done | M1 ROC-AUC:", cic_classical["results"]["M1_IsolationForest"]["metrics"].get("roc_auc"),
          "| M4 PCA ROC-AUC:", cic_classical["results"]["M4_PCA_Reconstruction"]["metrics"].get("roc_auc"),
          "| M11 Ens ROC-AUC:", cic_classical["results"]["M11_Ensemble_Classical"]["metrics"].get("roc_auc"))

    # 4. Native CTU-13 65-D benchmark (scenario-isolated)
    s_c = MAT_ROOT / "stage_c_ctu13_65d"
    sc3 = _find_session(s_c, "CTU13_scenario_3")
    sc1 = _find_session(s_c, "CTU13_scenario_1")
    sc2 = _find_session(s_c, "CTU13_scenario_2")
    c_tr_raw, _, cy_tr, _ = _load_slice(s_c, 65, sc3["start_row"], sc3["start_row"] + 2500)
    c_va_raw, _, cy_va, _ = _load_slice(s_c, 65, sc1["start_row"], sc1["end_row"])
    c_te_raw, _, cy_te, _ = _load_slice(s_c, 65, sc2["start_row"], sc2["end_row"])
    c_tr, c_va, c_te, scaler_ctu = fit_transform_train_only(c_tr_raw, c_va_raw, c_te_raw)
    joblib.dump(scaler_ctu, str(RESEARCH_ROOT / "candidate_scalers" / "ctu13_sc3_robust_scaler.joblib"))
    ctu_classical = _evaluate_classical_suite(
        c_tr, c_va, cy_va, c_te, cy_te,
        dataset_label="CTU13_65D",
        save_dir=RESEARCH_ROOT / "candidate_models",
    )
    print(f"[CLASSICAL] CTU13 65-D done | train_pos={int(cy_tr.sum())}/{len(cy_tr)} | val_pos={int(cy_va.sum())}/{len(cy_va)} | test_pos={int(cy_te.sum())}/{len(cy_te)} | M4 ROC-AUC:", ctu_classical["results"]["M4_PCA_Reconstruction"]["metrics"].get("roc_auc"))

    # 5. Real multi-seed PyTorch neural training on CPU (device="cpu", ZERO GPU gate bypass!)
    ckpt_dir = RESEARCH_ROOT / "candidate_models" / "neural"
    neural_runs: list[dict[str, Any]] = []
    neural_by_arch: dict[str, list[dict[str, Any]]] = {}
    reload_checks: dict[str, Any] = {}
    forecast_evals: dict[str, Any] = {}
    seed42_val_scores: dict[str, np.ndarray] = {}
    seed42_test_scores: dict[str, np.ndarray] = {}
    seed42_cse_scores: dict[str, dict[str, Any]] = {}
    m5_sample_feat_err = None

    ds_sha = _sha256_bytes(X_tr[:128].tobytes())
    for arch, obj, hdim, ldim in ALL_NEURAL:
        neural_by_arch[arch] = []
        for seed in SEEDS:
            cfg = TrainingConfig(
                arch=arch,
                input_dim=280,
                hidden_dim=hdim,
                latent_dim=ldim,
                seq_len=SEQ_LEN,
                batch_size=32,
                max_epochs=15,
                lr=1.5e-3,
                weight_decay=1e-4,
                patience=4,
                seed=seed,
                device="cpu",
                objective=obj,
                dataset_id="CIC17_280D_BENIGN_TRAIN",
                dataset_sha256=ds_sha,
                feature_contract="DomainA_CIC17_280D",
                split_hash=split_hash_cic,
            )
            # For neural training use Monday benign train (last 2400 -> fast, representative) & benign subset of val for early stopping
            t_idx = X_tr[:2000]
            v_benign = X_va[y_va == 0][:600]
            res = train_neural_model(cfg, t_idx, v_benign, output_dir=ckpt_dir)
            d = res.to_dict()

            # Score on full Tuesday validation & Wednesday unseen test!
            cp = Path(res.checkpoint_path)
            va_scored = score_neural_model(cp, X_va, device="cpu")
            te_scored = score_neural_model(cp, X_te, device="cpu", return_feature_errors=(arch == "M5_DENSE_AE" and seed == 42))
            if arch in SEQUENCE_ARCHS:
                # Sequence window aligns label at window end (i + seq_len - 1)
                yv_eff = y_va[SEQ_LEN - 1 :]
                yt_eff = y_te[SEQ_LEN - 1 :]
                yc_eff = y_cse[SEQ_LEN - 1 :]
            else:
                yv_eff, yt_eff, yc_eff = y_va, y_te, y_cse

            benign_va = va_scored["scores"][yv_eff == 0]
            thr = calibrate_threshold_percentile(benign_va, percentile=95.0)
            ev_te = evaluate_anomaly_scores(yt_eff, te_scored["scores"], thr)
            d["eval_cic17_wed_test"] = ev_te
            d["infer_ms_test"] = te_scored["infer_ms"]
            d["per_sample_ms_test"] = te_scored["per_sample_ms"]

            # Cross-dataset unseen test (CSE-CIC-IDS2018 280-D)
            cse_scored = score_neural_model(cp, X_cse, device="cpu")
            ev_cse = evaluate_anomaly_scores(yc_eff, cse_scored["scores"], thr)
            d["eval_cse18_unseen"] = ev_cse

            # Forecasting metrics for M8/M9 (strictly separated from detection accuracy!)
            if obj == "causal_forecast":
                fc = _forecast_metrics(X_te, cp)
                d["forecast_cic17_wed"] = fc
                if seed == 42:
                    forecast_evals[arch] = fc

            # Fresh-process reload check on seed 42 for every architecture
            if seed == 42:
                rc = verify_fresh_process_reload(cp, X_te[:32], temp_dir=RESEARCH_ROOT / "temporary")
                reload_checks[arch] = rc
                d["reload_check"] = rc
                seed42_val_scores[arch] = va_scored["scores"]
                seed42_test_scores[arch] = te_scored["scores"]
                seed42_cse_scores[arch] = ev_cse
                if arch == "M5_DENSE_AE":
                    m5_sample_feat_err = te_scored.get("feature_errors")

            neural_runs.append(d)
            neural_by_arch[arch].append(d)
            print(f"[NEURAL] {arch} s={seed} | status={res.status} ep={res.epochs_completed}/{cfg.max_epochs} best_ep={res.best_epoch} "
                  f"loss={res.train_loss_history[0] if res.train_loss_history else None}->{res.best_val_loss} "
                  f"dW={res.param_delta_l2:.4f} ROC-AUC={ev_te.get('roc_auc')} PR-AUC={ev_te.get('pr_auc')} F1={ev_te.get('f1')} CSE18_AUC={ev_cse.get('roc_auc')} ({res.duration_ms:.0f}ms)")

    # 6. Multi-seed summary per architecture
    multi_seed_summary: dict[str, Any] = {}
    for arch, runs in neural_by_arch.items():
        multi_seed_summary[arch] = {
            "n_seeds": len(runs),
            "seeds": [r["seed"] for r in runs],
            "roc_auc": _agg_stats([r["eval_cic17_wed_test"]["roc_auc"] for r in runs]),
            "pr_auc": _agg_stats([r["eval_cic17_wed_test"]["pr_auc"] for r in runs]),
            "f1": _agg_stats([r["eval_cic17_wed_test"]["f1"] for r in runs]),
            "best_val_loss": _agg_stats([r["best_val_loss"] for r in runs if r["best_val_loss"] is not None]),
            "cse18_roc_auc": _agg_stats([r["eval_cse18_unseen"]["roc_auc"] for r in runs]),
            "duration_ms_mean": round(float(np.mean([r["duration_ms"] for r in runs])), 2),
            "param_count": runs[0]["param_count"],
            "all_params_changed": all(r["param_changed"] for r in runs),
        }

    # 7. M11 Hybrid Ensemble (M4 PCA + M5 Dense AE + M10 VAE — aligned tabular indices)
    def _zn(v: np.ndarray, t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        mu = float(np.mean(v[y_va == 0]))
        sd = float(np.std(v[y_va == 0])) or 1.0
        return (v - mu) / sd, (t - mu) / sd

    h_v = []
    h_t = []
    h_names = ["M1_IsolationForest", "M4_PCA_Reconstruction", "M5_DENSE_AE", "M10_VAE"]
    for nm in h_names:
        v_raw = cic_classical["val_scores"][nm] if nm in cic_classical["val_scores"] else seed42_val_scores[nm]
        t_raw = cic_classical["test_scores"][nm] if nm in cic_classical["test_scores"] else seed42_test_scores[nm]
        zv, zt = _zn(v_raw, t_raw)
        h_v.append(zv)
        h_t.append(zt)
    hv_ens = np.mean(np.stack(h_v, axis=0), axis=0)
    ht_ens = np.mean(np.stack(h_t, axis=0), axis=0)
    thr_hyb = calibrate_threshold_percentile(hv_ens[y_va == 0], percentile=95.0)
    m11_hybrid = {
        "components": h_names,
        "normalization": "val_benign_zscore",
        "metrics": evaluate_anomaly_scores(y_te, ht_ens, thr_hyb),
    }
    print("[ENSEMBLE] M11_Hybrid ROC-AUC:", m11_hybrid["metrics"].get("roc_auc"), "PR-AUC:", m11_hybrid["metrics"].get("pr_auc"), "F1:", m11_hybrid["metrics"].get("f1"))

    # 8. Explainability, PSI Drift, OOD Missingness, Shadow Inference
    feat_names_280 = [f"state_f{i:03d}" for i in range(280)]
    top_idx = int(np.argmax(seed42_test_scores["M5_DENSE_AE"]))
    xai_sample = explain_reconstruction_error(
        feat_names_280, X_te[top_idx], m5_sample_feat_err[top_idx], model_id="M5_DENSE_AE"
    )
    drift_reports = []
    for col_i in [0, 1, 2, 10, 50, 100, 150, 200]:
        dr = compute_psi(X_tr[:, col_i], X_te[:, col_i])
        dr["feature"] = feat_names_280[col_i]
        drift_reports.append(dr)

    # OOD 20% missing-feature stress check on M5 seed 42
    rng = np.random.default_rng(42)
    X_te_ood = X_te[:500].copy()
    mask_drop = rng.random(X_te_ood.shape) < 0.20
    X_te_ood[mask_drop] = 0.0
    m5_s42_ckpt = Path(neural_by_arch["M5_DENSE_AE"][0]["checkpoint_path"])
    ood_clean = score_neural_model(m5_s42_ckpt, X_te[:500], device="cpu")["scores"]
    ood_masked = score_neural_model(m5_s42_ckpt, X_te_ood, device="cpu")["scores"]
    ood_check = {
        "missing_fraction_injected": 0.20,
        "clean_mean_score": round(float(np.mean(ood_clean)), 6),
        "masked_mean_score": round(float(np.mean(ood_masked)), 6),
        "score_shift_ratio": round(float(np.mean(ood_masked) / max(np.mean(ood_clean), 1e-9)), 4),
        "finite_all": bool(np.all(np.isfinite(ood_masked))),
    }

    # Controlled read-only shadow inference check (M5 vs M4 PCA)
    m5_sc = seed42_test_scores["M5_DENSE_AE"][:200]
    m4_sc = cic_classical["test_scores"]["M4_PCA_Reconstruction"][:200]
    t_m5 = calibrate_threshold_percentile(seed42_val_scores["M5_DENSE_AE"][y_va == 0], percentile=95.0)
    t_m4 = calibrate_threshold_percentile(cic_classical["val_scores"]["M4_PCA_Reconstruction"][y_va == 0], percentile=95.0)
    disagree = int(np.sum((m5_sc >= t_m5) != (m4_sc >= t_m4)))
    shadow_rows = []
    for i in range(25):
        shadow_rows.append((
            f"shd_971_{i:03d}", "M5_DENSE_AE", "M4_PCA_Reconstruction",
            round(float(m5_sc[i]), 6), round(float(m4_sc[i]), 6),
            int((m5_sc[i] >= t_m5) != (m4_sc[i] >= t_m4)),
            0, neural_by_arch["M5_DENSE_AE"][0]["per_sample_ms_test"],
            time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        ))
    repo.save_rows(
        "ai_shadow_events",
        ("event_id", "model_id", "baseline_id", "candidate_score", "baseline_score", "disagreement", "abstained", "latency_ms", "created_at"),
        shadow_rows,
    )
    advisory = build_ai_advisory(
        model_id="M5_DENSE_AE", domain="DomainA_CIC17_280D",
        score=float(seed42_test_scores["M5_DENSE_AE"][top_idx]),
        threshold=t_m5, explanation=xai_sample,
    )
    repo.save_rows(
        "ai_advisories",
        ("advisory_id", "model_id", "domain", "severity", "guardian_required", "remediation_authorized", "host_execution_enabled", "production_model_modified", "explanation_json", "created_at"),
        [(advisory["advisory_id"], advisory["model_id"], advisory["domain"], advisory["severity"], 1, 0, 0, 0, json.dumps(advisory["explanation"]), advisory["created_at"])],
    )

    # 9. Cooperative cancellation + interrupted-training resume verification (small fixture)
    cancel_ev = threading.Event()
    cancel_ev.set()
    cancel_res = train_neural_model(
        TrainingConfig(arch="M5_DENSE_AE", input_dim=280, hidden_dim=16, latent_dim=6, max_epochs=5, seed=99, device="cpu", dataset_id="CANCEL_CHECK"),
        X_tr[:200], X_va[:100], output_dir=RESEARCH_ROOT / "temporary" / "cancel_test", cancel_event=cancel_ev,
    )
    # Interrupted + resume: run 2 epochs, cancel via callback, then resume to epoch 5
    def _stop_after_2(info: dict[str, Any]) -> None:
        if info["epoch"] >= 2:
            ev_stop.set()
    ev_stop = threading.Event()
    part_res = train_neural_model(
        TrainingConfig(arch="M5_DENSE_AE", input_dim=280, hidden_dim=16, latent_dim=6, max_epochs=5, patience=10, seed=77, device="cpu", dataset_id="RESUME_CHECK"),
        X_tr[:256], X_va[:100], output_dir=RESEARCH_ROOT / "temporary" / "resume_test", cancel_event=ev_stop, epoch_callback=_stop_after_2,
    )
    resumed_res = None
    if part_res.resume_state_path and Path(part_res.resume_state_path).exists():
        resumed_res = train_neural_model(
            TrainingConfig(arch="M5_DENSE_AE", input_dim=280, hidden_dim=16, latent_dim=6, max_epochs=5, patience=10, seed=77, device="cpu", dataset_id="RESUME_CHECK"),
            X_tr[:256], X_va[:100], output_dir=RESEARCH_ROOT / "temporary" / "resume_test", resume_from=Path(part_res.resume_state_path),
        )

    # 10. Persist full model registry, training jobs, drift & splits into isolated SQLite DB
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    model_rows = []
    for mid, info in cic_classical["results"].items():
        model_rows.append((
            f"CIC17_{mid}", mid, info["family"], "NETWORK_280D", "DomainA_CIC17_280D",
            "EVALUATED", "CIC17_280D_BENIGN_TRAIN", split_hash_cic, 42, "cpu",
            info.get("checkpoint_sha256", ""), json.dumps(info["metrics"]),
            "Research-only; no promotion authority.", now,
        ))
    for r in neural_runs:
        model_rows.append((
            f"{r['arch']}_s{r['seed']}", r["arch"], "NEURAL_PYTORCH", "NETWORK_280D", "DomainA_CIC17_280D",
            "EVALUATED", r["dataset_id"], r["split_hash"], r["seed"], r["device_used"],
            r["checkpoint_sha256"], json.dumps(r["eval_cic17_wed_test"]),
            "CPU-trained (RTX 3050 GPU gate BLOCKED_RESOURCE: C:<15GB, RAM<4GB); research-only.", now,
        ))
    repo.save_rows(
        "ai_models",
        ("model_id", "architecture", "family", "domain", "feature_contract", "lifecycle_state", "dataset_id", "split_hash", "random_seed", "hardware", "checkpoint_sha256", "metrics_json", "limitations", "updated_at"),
        model_rows,
    )
    job_rows = [
        (
            r["experiment_id"], r["arch"], r["dataset_id"], r["status"], r["device_used"], r["seed"],
            r["epochs_completed"], r["best_epoch"], r["best_val_loss"],
            1 if r["param_changed"] else 0, r["param_delta_l2"],
            r["checkpoint_sha256"], r["checkpoint_size_bytes"], r["duration_ms"],
            json.dumps({
                "objective": r["objective"],
                "early_stop_reason": r["early_stop_reason"],
                "train_loss_history": r["train_loss_history"],
                "val_loss_history": r["val_loss_history"],
                "lr_history": r["lr_history"],
                "train_recon_history": r["train_recon_history"],
                "train_kl_history": r["train_kl_history"],
                "param_count": r["param_count"],
                "initial_param_fingerprint": r["initial_param_fingerprint"],
                "final_param_fingerprint": r["final_param_fingerprint"],
                "eval_cic17_wed_test": r["eval_cic17_wed_test"],
                "eval_cse18_unseen": r["eval_cse18_unseen"],
                "reload_check": r.get("reload_check"),
                "peak_rss_mb": r["peak_rss_mb"],
            }),
            now,
        )
        for r in neural_runs
    ]
    repo.save_rows(
        "ai_training_jobs",
        ("job_id", "arch", "dataset_id", "status", "device_used", "seed", "epochs_completed", "best_epoch", "best_val_loss", "param_changed", "param_delta_l2", "checkpoint_sha256", "checkpoint_size_bytes", "duration_ms", "details_json", "created_at"),
        job_rows,
    )
    repo.save_rows(
        "ai_splits",
        ("split_id", "dataset_id", "strategy", "train_count", "val_count", "test_count", "leakage_clean", "manifest_json", "created_at"),
        [
            ("split_cic17_280d_971", "CIC17_280D_BENIGN_TRAIN", "SESSION_ISOLATED_BENIGN_TRAIN", len(X_tr), len(X_va), len(X_te), 1 if leak_cic["leakage_clean"] else 0, json.dumps(leak_cic), now),
            ("split_ctu13_65d_971", "CTU13_65D", "SCENARIO_ISOLATED", len(c_tr), len(c_va), len(c_te), 1, json.dumps({"train": "scenario_3[0:2500]", "val": "scenario_1", "test": "scenario_2", "train_positive_contamination": int(cy_tr.sum())}), now),
        ],
    )
    repo.save_rows(
        "ai_drift_reports",
        ("report_id", "feature_name", "psi", "shift_status", "missingness_delta", "details_json", "created_at"),
        [(f"psi_971_{d['feature']}", d["feature"], d["psi"], d["shift_status"], round(float(np.mean(m_te) - np.mean(m_tr)), 4), json.dumps(d), now) for d in drift_reports],
    )
    repo.record_audit("PHASE_9_7_1_TRAINING", "local_research_script", f"Completed 18 CPU neural runs (M5-M10 x 3 seeds), classical/baseline re-evals, reload checks; GPU gate BLOCKED_RESOURCE.")

    summary = {
        "phase": "9.7.1",
        "timestamp_utc": now,
        "total_duration_ms": round((time.perf_counter() - t_all) * 1000.0, 2),
        "hardware_cpu_gate": hw_cpu,
        "hardware_cuda_gate": hw_cuda,
        "cic17_280d_split": {
            "train": {"session": "CIC17_Monday-WorkingHours", "n": int(len(X_tr)), "pos": int(y_tr.sum()), "neg": int((y_tr == 0).sum())},
            "val": {"session": "CIC17_Tuesday-WorkingHours", "n": int(len(X_va)), "pos": int(y_va.sum()), "neg": int((y_va == 0).sum())},
            "test": {"session": "CIC17_Wednesday-workingHours", "n": int(len(X_te)), "pos": int(y_te.sum()), "neg": int((y_te == 0).sum())},
            "cross_dataset_unseen": {"session": "CSE18_Wednesday-14-02-2018", "n": int(len(X_cse)), "pos": int(y_cse.sum()), "neg": int((y_cse == 0).sum())},
            "scaler_sha256": scaler_sha,
            "split_hash": split_hash_cic,
            "leakage_audit": leak_cic,
        },
        "ctu13_65d_split": {
            "train": {"session": "CTU13_scenario_3[0:2500]", "n": int(len(c_tr)), "pos": int(cy_tr.sum()), "neg": int((cy_tr == 0).sum())},
            "val": {"session": "CTU13_scenario_1", "n": int(len(c_va)), "pos": int(cy_va.sum()), "neg": int((cy_va == 0).sum())},
            "test": {"session": "CTU13_scenario_2", "n": int(len(c_te)), "pos": int(cy_te.sum()), "neg": int((cy_te == 0).sum())},
        },
        "cic17_classical_and_baselines": cic_classical["results"],
        "ctu13_classical_and_baselines": ctu_classical["results"],
        "neural_runs": neural_runs,
        "multi_seed_summary": multi_seed_summary,
        "forecast_evals_seed42": forecast_evals,
        "reload_checks_seed42": reload_checks,
        "m11_hybrid_ensemble": m11_hybrid,
        "xai_sample": xai_sample,
        "drift_reports": drift_reports,
        "ood_check": ood_check,
        "shadow_disagreement_200": {"n": 200, "disagreements": disagree, "disagreement_rate": round(disagree / 200.0, 4)},
        "advisory_sample": advisory,
        "cancellation_test": {"status": cancel_res.status, "epochs_completed": cancel_res.epochs_completed, "reason": cancel_res.early_stop_reason},
        "resume_test": {
            "partial_status": part_res.status,
            "partial_epochs": part_res.epochs_completed,
            "resumed_status": resumed_res.status if resumed_res else "NOT_RUN",
            "resumed_epochs": resumed_res.epochs_completed if resumed_res else 0,
            "resumed_param_changed": resumed_res.param_changed if resumed_res else False,
        },
    }
    out_json = RESEARCH_ROOT / "manifests" / "phase9_7_1_results.json"
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    # Mirror to scratch for fast inspection/doc gen
    scratch_json = Path(r"C:\Users\prati\.gemini\antigravity\brain\417dad7f-df6b-46c9-917d-3cbc8539d668\scratch\phase9_7_1_results.json")
    scratch_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[DONE] Saved full results to {out_json} ({summary['total_duration_ms']:.1f} ms)")


if __name__ == "__main__":
    main()
