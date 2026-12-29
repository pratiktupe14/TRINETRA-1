"""TRINETRA v3.0 Phase 9.9E — Complete CPU-Only Early Warning, Uncertainty, Calibration,
Ensemble, Attribution, Generalization & Digital Twin Scientific Validation Runner.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import psutil
import pyarrow as pa
import pyarrow.parquet as pq
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from shield_rca.v3.predictive_world_model.early_warning_engine import (
    block_bootstrap_mae_ci,
    build_attack_episodes,
    compute_state_risk_score,
    evaluate_early_warnings,
)
from shield_rca.v3.predictive_world_model.forecasting import (
    compute_forecast_metrics,
    fit_eval_ridge_forecast,
)
from shield_rca.v3.predictive_world_model.integration_bridges import (
    apply_ensemble,
    build_cyberheal_forecast_advisory,
    build_predictive_digital_twin_snapshot,
    compute_model_disagreement,
    fit_val_weighted_ensemble,
    validate_incident_bridge_hard_negatives,
)
from shield_rca.v3.predictive_world_model.neural_world_models import (
    build_multi_horizon_arrays,
    predict_wm_checkpoint,
)
from shield_rca.v3.predictive_world_model.storage_99e import Predictive99ERepository
from shield_rca.v3.predictive_world_model.temporal_engine import apply_frozen_scaler
from shield_rca.v3.predictive_world_model.uncertainty_explainability import (
    calibrate_prediction_intervals,
    compute_attribution_stability,
    compute_calibration_metrics,
    compute_distribution_shift_psi,
    compute_state_delta_attribution,
)

MAT_ROOT = Path(r"D:\TRINETRA\phase6_2_materialized")
P99D_ROOT = Path(r"D:\TRINETRA\research\v3\phase9_9\phase9_9D")
OUT_ROOT = Path(r"D:\TRINETRA\research\v3\phase9_9\phase9_9E")
CTX = 8
HORIZONS = (1, 3, 5, 10)


def _load(sd: Path, dim: int, st: int, en: int) -> tuple[np.ndarray, np.ndarray]:
    cp = json.loads((sd / "checkpoint.json").read_text(encoding="utf-8"))
    cap = int(cp["capacity_rows"])
    states = np.memmap(sd / "states.f32.mmap", dtype=np.float32, mode="r", shape=(cap, dim))
    labels = np.memmap(sd / "labels.i64.mmap", dtype=np.int64, mode="r")
    return np.array(states[st:en], dtype=np.float32, copy=True), np.array(labels[st:en], dtype=np.int64, copy=True)


def _find_ckpt(p99d_runs: list[dict], arch: str, seed: int = 42) -> Path:
    for r in p99d_runs:
        if r["arch"] == arch and r["seed"] == seed:
            return Path(r["checkpoint_path"])
    raise KeyError(f"Checkpoint {arch} s={seed} not found")


def main() -> None:
    t0 = time.perf_counter()
    for sub in ("manifests", "parquet", "evaluation", "logs"):
        (OUT_ROOT / sub).mkdir(parents=True, exist_ok=True)
    repo = Predictive99ERepository(OUT_ROOT / "trinetra_predictive_99e.sqlite")

    p99d = json.loads((P99D_ROOT / "manifests" / "phase9_9d_results.json").read_text(encoding="utf-8"))
    scaler = joblib.load(str(P99D_ROOT / "scalers" / "cic17_280d_robust_p99d.joblib"))

    s_a = MAT_ROOT / "stage_a_cic2017_280d"
    cp_a = json.loads((s_a / "checkpoint.json").read_text(encoding="utf-8"))
    def _sess(sid: str) -> dict: return next(s for s in cp_a["sessions"] if s["session_id"] == sid)

    mon = _sess("CIC17_Monday-WorkingHours")
    tue = _sess("CIC17_Tuesday-WorkingHours")
    wed = _sess("CIC17_Wednesday-workingHours")
    # GENUINELY UNTOUCHED HOLDOUT SESSIONS (never used in 9.7.1, 9.9C, or 9.9D!)
    thu_web = _sess("CIC17_Thursday-WorkingHours-Morning-WebAttacks")
    fri_ddos = _sess("CIC17_Friday-WorkingHours-Afternoon-DDos")

    X_tr_r, y_tr = _load(s_a, 280, mon["start_row"], mon["start_row"] + 6000)
    X_va_r, y_va = _load(s_a, 280, tue["start_row"], tue["start_row"] + 3000)
    X_we_r, y_we = _load(s_a, 280, wed["start_row"], wed["start_row"] + 3000)
    X_th_r, y_th = _load(s_a, 280, thu_web["start_row"], thu_web["start_row"] + 3000)
    X_fr_r, y_fr = _load(s_a, 280, fri_ddos["start_row"], fri_ddos["start_row"] + 3000)

    X_tr = apply_frozen_scaler(scaler, X_tr_r)
    X_va = apply_frozen_scaler(scaler, X_va_r)
    X_we = apply_frozen_scaler(scaler, X_we_r)
    X_th = apply_frozen_scaler(scaler, X_th_r)
    X_fr = apply_frozen_scaler(scaler, X_fr_r)

    s_b = MAT_ROOT / "stage_b_cse2018_30sbins_280d"
    cp_b = json.loads((s_b / "checkpoint.json").read_text(encoding="utf-8"))
    cse_s = next(s for s in cp_b["sessions"] if s["session_id"] == "CSE18_Wednesday-14-02-2018")
    X_cs_r, y_cs = _load(s_b, 280, cse_s["start_row"], cse_s["end_row"])
    X_cs = apply_frozen_scaler(scaler, X_cs_r)

    valid_mask = (np.std(X_tr, axis=0) >= 1e-8).astype(np.float32)
    benign_center = np.median(X_tr, axis=0)
    train_naive_mae = float(np.mean(np.abs(X_tr[1:] - X_tr[:-1])))

    # 1. Load Phase 9.9D seed=42 checkpoints + fit aligned RidgeResidual K=1,3,5,10
    ck_lstm = _find_ckpt(p99d["neural_runs"], "WM_N4_LSTM", 42)
    ck_lstm_101 = _find_ckpt(p99d["neural_runs"], "WM_N4_LSTM", 101)
    ck_xfmr = _find_ckpt(p99d["neural_runs"], "WM_N6_COMPACT_TRANSFORMER", 42)
    ck_grua = _find_ckpt(p99d["neural_runs"], "WM_N3_GRU_ATTENTION", 42)

    ridge_models: dict[int, Any] = {}
    for h in HORIZONS:
        rf = fit_eval_ridge_forecast(X_tr, X_va, X_we, horizon=h, residual=True)
        ridge_models[h] = rf["model"]

    def _predict_all(X: np.ndarray) -> tuple[dict[str, np.ndarray], np.ndarray, np.ndarray]:
        p_l, y_all, last = build_multi_horizon_arrays(X, context_len=CTX, horizons=HORIZONS)[0:3]
        pl, _, _ = predict_wm_checkpoint(ck_lstm, X)
        px, _, _ = predict_wm_checkpoint(ck_xfmr, X)
        pg, _, _ = predict_wm_checkpoint(ck_grua, X)
        pr = np.stack([last + ridge_models[h].predict(last) for h in HORIZONS], axis=1).astype(np.float32)
        pb0 = np.stack([last for _ in HORIZONS], axis=1).astype(np.float32)
        return {"B0_Persistence": pb0, "B6_RidgeResidual": pr, "WM_N4_LSTM": pl, "WM_N6_TRANSFORMER": px, "WM_N3_GRU_ATTN": pg}, y_all, last

    va_p, va_y, va_last = _predict_all(X_va)
    we_p, we_y, we_last = _predict_all(X_we)
    th_p, th_y, th_last = _predict_all(X_th)
    fr_p, fr_y, fr_last = _predict_all(X_fr)
    cs_p, cs_y, cs_last = _predict_all(X_cs)

    # 2. Validation-only Ensembles (fitted STRICTLY on Tuesday val!)
    ens_cands = ["B6_RidgeResidual", "WM_N4_LSTM", "WM_N6_TRANSFORMER", "WM_N3_GRU_ATTN"]
    w_val = fit_val_weighted_ensemble({k: va_p[k] for k in ens_cands}, va_y)
    w_eq = {k: 0.25 for k in ens_cands}
    w_rl = fit_val_weighted_ensemble({"B6_RidgeResidual": va_p["B6_RidgeResidual"], "WM_N4_LSTM": va_p["WM_N4_LSTM"]}, va_y)
    w_rx = fit_val_weighted_ensemble({"B6_RidgeResidual": va_p["B6_RidgeResidual"], "WM_N6_TRANSFORMER": va_p["WM_N6_TRANSFORMER"]}, va_y)

    ensemble_results = []
    for ename, weights in [("Ensemble_EqualWeight", w_eq), ("Ensemble_ValWeighted", w_val), ("Ensemble_Ridge_LSTM", w_rl), ("Ensemble_Ridge_Transformer", w_rx)]:
        for dlabel, dp, dy, dlast in [("Wednesday_PREV_EVAL", we_p, we_y, we_last), ("Thursday_WebAttacks_UNTOUCHED", th_p, th_y, th_last), ("Friday_DDos_UNTOUCHED", fr_p, fr_y, fr_last), ("CSE18_EXTERNAL", cs_p, cs_y, cs_last)]:
            ep = apply_ensemble(dp, weights)
            for hi, h in enumerate((1, 10)):
                m = compute_forecast_metrics(dy[:, hi if h == 1 else 3, :], ep[:, hi if h == 1 else 3, :], dlast, train_naive_mae=train_naive_mae)
                ensemble_results.append({"ensemble": ename, "dataset": dlabel, "horizon": h, "mae": m["mae"], "persistence_mae": m["persistence_mae"], "imp_vs_persist_pct": m["improvement_vs_persistence_mae_pct"], "mase": m["mase"]})
    print("[ENSEMBLE] Val weights:", w_val)

    # 3. Early Warning Evaluation on GENUINELY UNTOUCHED Friday-DDos & Thursday-WebAttacks (+ Tuesday calibration threshold!)
    # Calibrate threshold strictly on Tuesday validation BENIGN subset (p95)!
    va_iss = list(range(CTX - 1, len(X_va) - max(HORIZONS)))
    va_y_iss = y_va[va_iss]
    va_risk_cur = compute_state_risk_score(va_last, benign_center, valid_mask)
    va_risk_ridge_k10 = compute_state_risk_score(va_p["B6_RidgeResidual"][:, 3, :], benign_center, valid_mask)
    va_risk_lstm_k10 = compute_state_risk_score(va_p["WM_N4_LSTM"][:, 3, :], benign_center, valid_mask)
    va_risk_xfmr_k10 = compute_state_risk_score(va_p["WM_N6_TRANSFORMER"][:, 3, :], benign_center, valid_mask)

    thr_cur = float(np.percentile(va_risk_cur[va_y_iss == 0], 95))
    thr_ridge = float(np.percentile(va_risk_ridge_k10[va_y_iss == 0], 95))
    thr_lstm = float(np.percentile(va_risk_lstm_k10[va_y_iss == 0], 95))
    thr_xfmr = float(np.percentile(va_risk_xfmr_k10[va_y_iss == 0], 95))

    ew_results = []
    for dlabel, sid, X_d, y_d, dp in [
        ("CIC17_Fri_DDos_UNTOUCHED", "CIC17_Friday-WorkingHours-Afternoon-DDos", X_fr, y_fr, fr_p),
        ("CIC17_Thu_WebAttacks_UNTOUCHED", "CIC17_Thursday-WorkingHours-Morning-WebAttacks", X_th, y_th, th_p),
        ("CIC17_Wed_PREV_EVAL", "CIC17_Wednesday-workingHours", X_we, y_we, we_p),
    ]:
        iss = list(range(CTX - 1, len(X_d) - max(HORIZONS)))
        last_d = dp["B0_Persistence"][:, 0, :]
        disag = compute_model_disagreement({k: dp[k][:, 3, :] for k in ens_cands})
        for mid, sc, thr in [
            ("Historical_CurrentRisk_Baseline", compute_state_risk_score(last_d, benign_center, valid_mask), thr_cur),
            ("B6_RidgeResidual_K10", compute_state_risk_score(dp["B6_RidgeResidual"][:, 3, :], benign_center, valid_mask), thr_ridge),
            ("WM_N4_LSTM_K10", compute_state_risk_score(dp["WM_N4_LSTM"][:, 3, :], benign_center, valid_mask), thr_lstm),
            ("WM_N6_TRANSFORMER_K10", compute_state_risk_score(dp["WM_N6_TRANSFORMER"][:, 3, :], benign_center, valid_mask), thr_xfmr),
        ]:
            ev = evaluate_early_warnings(
                y_d, iss, sc, thr, forecast_horizon=10,
                model_id=mid, dataset_id=dlabel, session_id=sid,
                pre_onset_window=30, cooldown_steps=5, uncertainty_scores=disag,
            )
            ew_results.append(ev)
            print(f"[EW] {dlabel} | {mid:<30} | ROC={ev['step_metrics']['roc_auc']} PR={ev['step_metrics']['pr_auc']} ep_early={ev['episode_metrics']['early_warnings_matched']}/{ev['episode_metrics']['eligible_pre_onset_episodes']} lead={ev['episode_metrics']['median_lead_steps']}")

    # 4. Split-Conformal Prediction Intervals (80%, 90%, 95%) calibrated on Tuesday val residuals!
    intervals = {}
    for mid in ("B6_RidgeResidual", "WM_N4_LSTM", "WM_N6_TRANSFORMER"):
        val_err = np.abs(va_y[:, 0, :] - va_p[mid][:, 0, :])
        fr_err = np.abs(fr_y[:, 0, :] - fr_p[mid][:, 0, :])
        intervals[mid] = calibrate_prediction_intervals(val_err, fr_err, levels=(0.80, 0.90, 0.95))

    # 5. Probability Calibration (Brier + ECE) via logistic calibrator fit ONLY on Tuesday val!
    va_future10 = np.array([int(np.any(y_va[i + 1 : i + 11] == 1)) for i in va_iss], dtype=np.int64)
    fr_iss = list(range(CTX - 1, len(X_fr) - max(HORIZONS)))
    fr_future10 = np.array([int(np.any(y_fr[i + 1 : i + 11] == 1)) for i in fr_iss], dtype=np.int64)
    lr_cal = LogisticRegression()
    lr_cal.fit(va_risk_ridge_k10[:, None], va_future10)
    fr_probs = lr_cal.predict_proba(compute_state_risk_score(fr_p["B6_RidgeResidual"][:, 3, :], benign_center, valid_mask)[:, None])[:, 1]
    cal_metrics = compute_calibration_metrics(fr_future10, fr_probs)
    print("[CAL] Fri-DDos K=10 warning Brier:", cal_metrics["brier_score"], "ECE:", cal_metrics["ece"])

    # 6. Block Bootstrap 95% CI (MAE on untouched Friday-DDos K=1)
    boot_ci = {
        "B0_Persistence_K1": block_bootstrap_mae_ci(np.mean(np.abs(fr_y[:, 0, :] - fr_last), axis=1)),
        "B6_RidgeResidual_K1": block_bootstrap_mae_ci(np.mean(np.abs(fr_y[:, 0, :] - fr_p["B6_RidgeResidual"][:, 0, :]), axis=1)),
        "WM_N4_LSTM_K1": block_bootstrap_mae_ci(np.mean(np.abs(fr_y[:, 0, :] - fr_p["WM_N4_LSTM"][:, 0, :]), axis=1)),
    }

    # 7. State Delta Attribution + Seed Stability (LSTM s=42 vs s=101)
    pl_101, _, _ = predict_wm_checkpoint(ck_lstm_101, X_fr)
    sample_idx = 50
    attr_42 = compute_state_delta_attribution(fr_last[sample_idx], fr_p["WM_N4_LSTM"][sample_idx, 0, :])
    attr_stab = compute_attribution_stability(fr_p["WM_N4_LSTM"][sample_idx, 0, :] - fr_last[sample_idx], pl_101[sample_idx, 0, :] - fr_last[sample_idx])

    # 8. Distribution Shift (PSI) & Robustness Stress (20% missingness, noise)
    shift = {
        "Mon_to_Wed": compute_distribution_shift_psi(X_tr, X_we),
        "Mon_to_Fri_DDos": compute_distribution_shift_psi(X_tr, X_fr),
        "Mon_to_CSE18": compute_distribution_shift_psi(X_tr, X_cs),
    }
    rng = np.random.default_rng(42)
    X_fr_miss = X_fr.copy()
    X_fr_miss[rng.random(X_fr_miss.shape) < 0.20] = 0.0
    pm, ym, lm = predict_wm_checkpoint(ck_lstm, X_fr_miss)
    robustness = {
        "clean_lstm_k1_mae": round(float(np.mean(np.abs(fr_y[:, 0, :] - fr_p["WM_N4_LSTM"][:, 0, :]))), 6),
        "missing20_lstm_k1_mae": round(float(np.mean(np.abs(ym[:, 0, :] - pm[:, 0, :]))), 6),
        "missing20_finite": bool(np.isfinite(pm).all()),
    }

    # 9. Predictive Digital Twin + Incident Hard-Negative Bridge + CyberHeal Advisory Packet
    fr_risk_obs = compute_state_risk_score(fr_last, benign_center, valid_mask)
    fr_risk_pred = compute_state_risk_score(fr_p["WM_N4_LSTM"][:, 3, :], benign_center, valid_mask)
    fr_disag = compute_model_disagreement({k: fr_p[k][:, 3, :] for k in ens_cands})
    twin_snap = build_predictive_digital_twin_snapshot(
        session_id="CIC17_Friday-WorkingHours-Afternoon-DDos",
        issuance_step=int(fr_iss[sample_idx]), horizon_steps=10,
        observed_risk=float(fr_risk_obs[sample_idx]), predicted_risk=float(fr_risk_pred[sample_idx]),
        uncertainty=float(intervals["WM_N4_LSTM"][1]["interval_half_width"]),
        disagreement=float(fr_disag[sample_idx]), model_id="WM_N4_LSTM",
        attribution_summary=attr_42["human_summary"],
    )
    inc_bridge_test = validate_incident_bridge_hard_negatives()
    sample_w = ew_results[2]["warnings_sample"][0] if ew_results[2]["warnings_sample"] else {"warning_id": "wrn_none", "model_id": "WM_N4_LSTM_K10", "forecast_horizon_steps": 10, "risk_score": 0.0, "uncertainty": 0.0}
    advisory = build_cyberheal_forecast_advisory(sample_w, attr_42)

    # 10. Save Parquet trajectories + SQLite WAL metadata
    pq_path = OUT_ROOT / "parquet" / "fri_ddos_forecast_trajectory.parquet"
    tbl = pa.table({
        "issuance_step": pa.array(fr_iss, type=pa.int64()),
        "obs_risk": pa.array(fr_risk_obs, type=pa.float32()),
        "ridge_k10_risk": pa.array(compute_state_risk_score(fr_p["B6_RidgeResidual"][:, 3, :], benign_center, valid_mask), type=pa.float32()),
        "lstm_k10_risk": pa.array(fr_risk_pred, type=pa.float32()),
        "model_disagreement": pa.array(fr_disag, type=pa.float32()),
        "future_attack_label": pa.array(fr_future10, type=pa.int64()),
    })
    pq.write_table(tbl, str(pq_path))
    repo.save_rows(
        "pe_episodes",
        ("episode_id", "session_id", "start_idx", "end_idx", "duration_steps", "has_pre_onset_context"),
        [(e["episode_id"], e["session_id"], e["start_idx"], e["end_idx"], e["duration_steps"], int(e["has_pre_onset_context"])) for e in ew_results[0]["episodes_sample"]],
    )
    repo.save_rows(
        "pe_warnings",
        ("warning_id", "model_id", "dataset_id", "session_id", "issued_at_step", "forecast_horizon_steps", "risk_score", "uncertainty", "evidence_class", "details_json"),
        [(w["warning_id"], w["model_id"], w["dataset_id"], w["session_id"], w["issued_at_step"], w["forecast_horizon_steps"], w["risk_score"], w["uncertainty"], w["evidence_class"], json.dumps(w)) for ev in ew_results for w in ev["warnings_sample"][:10]],
    )
    repo.save_rows("pe_calibration", ("cal_id", "model_id", "horizon", "brier_score", "ece", "details_json"), [("cal_fr_ridge_k10", "B6_RidgeResidual", 10, cal_metrics["brier_score"], cal_metrics["ece"], json.dumps(cal_metrics))])
    repo.save_rows("pe_twin_snapshots", ("twin_snapshot_id", "session_id", "model_id", "issuance_step", "details_json"), [(twin_snap["twin_snapshot_id"], twin_snap["session_id"], twin_snap["model_id"], twin_snap["issuance_step"], json.dumps(twin_snap))])
    repo.save_rows("pe_advisories", ("advisory_id", "warning_id", "model_id", "guardian_required", "remediation_authorized", "details_json"), [(advisory["advisory_id"], advisory["warning_id"], advisory["model_id"], 1, 0, json.dumps(advisory))])
    repo.record_audit("PHASE_9_9E_VALIDATION", "local_research_script", f"Completed untouched holdout EW, conformal intervals, Brier/ECE, PSI, attribution & Parquet export.")

    # 11. Warm inference latency benchmark (100, 1k, 10k)
    lat_bench = []
    for n_b in (100, 1000, 10000):
        Xb = np.tile(X_fr[:100], (max(1, n_b // 100), 1))[:n_b]
        t_l0 = time.perf_counter()
        _ = Xb + ridge_models[1].predict(Xb)
        dur = (time.perf_counter() - t_l0) * 1000.0
        lat_bench.append({"n_records": n_b, "ridge_k1_ms": round(dur, 3), "throughput_rps": round(n_b / max(dur / 1000.0, 1e-6), 1)})

    summary = {
        "phase": "9.9E",
        "untouched_holdouts": ["CIC17_Thursday-WorkingHours-Morning-WebAttacks", "CIC17_Friday-WorkingHours-Afternoon-DDos"],
        "previously_evaluated": ["CIC17_Wednesday-workingHours"],
        "val_ensemble_weights": w_val,
        "ensemble_results": ensemble_results,
        "early_warning_results": ew_results,
        "prediction_intervals_fri_ddos_k1": intervals,
        "calibration_fri_ddos_k10": cal_metrics,
        "block_bootstrap_ci_fri_ddos_k1": boot_ci,
        "state_delta_attribution_sample": attr_42,
        "attribution_seed_stability_lstm": attr_stab,
        "distribution_shift_psi": shift,
        "robustness": robustness,
        "digital_twin_snapshot": twin_snap,
        "incident_bridge_hard_negatives": inc_bridge_test,
        "cyberheal_advisory_sample": advisory,
        "latency_benchmarks": lat_bench,
        "db_integrity": repo.integrity_check(),
        "db_counts": repo.get_counts(),
        "parquet_rows": len(fr_iss),
        "parquet_bytes": pq_path.stat().st_size,
        "total_duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "peak_rss_mb": round(psutil.Process(os.getpid()).memory_info().rss / (1024**2), 2),
    }
    out_j = OUT_ROOT / "manifests" / "phase9_9e_results.json"
    out_j.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    Path(r"C:\Users\prati\.gemini\antigravity\brain\417dad7f-df6b-46c9-917d-3cbc8539d668\scratch\phase9_9e_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[DONE] Phase 9.9E complete in {summary['total_duration_ms']}ms | RSS={summary['peak_rss_mb']}MB | DB={summary['db_integrity']}")


if __name__ == "__main__":
    main()
