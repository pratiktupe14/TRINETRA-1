"""TRINETRA v3.0 Phase 9.9B & 9.9C — Reproducible CPU-Only Research Runner.

Executes Phase 9.9B (correlation fix check, 280-D/65-D audit, lazy temporal indexing,
negative leakage tests, preprocessing) and Phase 9.9C (B0-B6 multi-horizon K=1,3,5,10,
exact MASE, Ridge direct/residual + reload check, external CSE-CIC-IDS2018 generalization,
CTU-13 independent eval, feature attribution, session reliability & 9.9D config math).
NO GPU training. NO Phase 9.9D neural training.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import run_phase9_8_eval_and_benchmarks as p98
from shield_rca.network_state.state_schema import STATE_FEATURE_NAMES
from shield_rca.v3.incident_intelligence.correlation_engine import correlate_events
from shield_rca.v3.incident_intelligence.deduplication import classify_ingestion
from shield_rca.v3.incident_intelligence.evidence_contracts import normalize_event
from shield_rca.v3.predictive_world_model.config import (
    DEFAULT_MATERIALIZED_ROOT,
    DEFAULT_RESEARCH_ROOT,
    SUPPORTED_CONTEXTS,
    SUPPORTED_HORIZONS,
)
from shield_rca.v3.predictive_world_model.feature_audit import (
    audit_feature_matrix,
    build_280d_contract_rows,
)
from shield_rca.v3.predictive_world_model.forecasting import (
    check_seasonal_support,
    compute_forecast_metrics,
    estimate_phase9_9d_neural_configs,
    fit_eval_ridge_forecast,
    forecast_baselines_horizon,
)
from shield_rca.v3.predictive_world_model.temporal_engine import (
    apply_frozen_scaler,
    build_lazy_window_indices,
    detect_temporal_leakage,
    fit_train_only_scaler,
)

MAT_ROOT = Path(DEFAULT_MATERIALIZED_ROOT)
RES_ROOT = Path(DEFAULT_RESEARCH_ROOT)


def _load_slice(stage_dir: Path, dim: int, st: int, en: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    cp = json.loads((stage_dir / "checkpoint.json").read_text(encoding="utf-8"))
    cap = int(cp["capacity_rows"])
    states = np.memmap(stage_dir / "states.f32.mmap", dtype=np.float32, mode="r", shape=(cap, dim))
    masks = np.memmap(stage_dir / "masks.f32.mmap", dtype=np.float32, mode="r", shape=(cap, dim))
    labels = np.memmap(stage_dir / "labels.i64.mmap", dtype=np.int64, mode="r")
    ts = np.memmap(stage_dir / "timestamps.f64.mmap", dtype=np.float64, mode="r")
    return (
        np.array(states[st:en], dtype=np.float32, copy=True),
        np.array(masks[st:en], dtype=np.float32, copy=True),
        np.array(labels[st:en], dtype=np.int64, copy=True),
        np.array(ts[st:en], dtype=np.float64, copy=True),
    )


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _verify_p98_correlation_fix() -> dict[str, Any]:
    raw = p98._make_controlled_fixture_events()
    seen_k, seen_s, kept = set(), {}, []
    for r in raw:
        e = normalize_event(r, default_namespace="controlled_fixture")
        if classify_ingestion(e, seen_k, seen_s)["persist"]:
            kept.append(e)
    src_to_id = {e.source_event_id: e.evidence_id for e in kept}
    corrs = correlate_events(kept, window_key="5m")
    pred = {tuple(sorted((c["evidence_a_id"], c["evidence_b_id"]))) for c in corrs if c["outcome"] == "CORRELATED"}
    gt = {
        tuple(sorted((src_to_id["ep_1"], src_to_id["app_1"]))),
        tuple(sorted((src_to_id["auth_1"], src_to_id["net_1"]))),
        tuple(sorted((src_to_id["auth_2"], src_to_id["net_1"]))),
        tuple(sorted((src_to_id["net_1"], src_to_id["det_1"]))),
        tuple(sorted((src_to_id["ep_1"], src_to_id["ai_1"]))),
        tuple(sorted((src_to_id["app_1"], src_to_id["ai_1"]))),
    }
    tp, fp, fn = len(pred & gt), len(pred - gt), len(gt - pred)
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    return {
        "before_phase9_8": {"tp": 6, "fp": 3, "fn": 0, "precision": 0.6667, "recall": 1.0, "f1": 0.8},
        "after_phase9_9b_fix": {"tp": tp, "fp": fp, "fn": fn, "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)},
        "conflicting_edges": sum(1 for c in corrs if c["outcome"] == "CONFLICTING_EVIDENCE"),
        "possibly_related_edges": sum(1 for c in corrs if c["outcome"] == "POSSIBLY_RELATED"),
    }


def main() -> None:
    t0 = time.perf_counter()
    for sub in ("manifests", "candidate_models", "candidate_scalers", "logs"):
        (RES_ROOT / sub).mkdir(parents=True, exist_ok=True)

    # 1. Phase 9.8 correlation defect fix verification
    corr_fix = _verify_p98_correlation_fix()
    print("[9.8 FIX]", corr_fix["before_phase9_8"], "->", corr_fix["after_phase9_9b_fix"])

    # 2. Phase 9.9B dataset inventory, feature quality & lazy window counts
    datasets_meta: dict[str, Any] = {}
    feature_quality: dict[str, Any] = {}
    seq_manifest: dict[str, Any] = {}
    for sub, dim in [("stage_a_cic2017_280d", 280), ("stage_b_cse2018_30sbins_280d", 280), ("stage_c_ctu13_65d", 65)]:
        sd = MAT_ROOT / sub
        cp = json.loads((sd / "checkpoint.json").read_text(encoding="utf-8"))
        rc = int(cp["row_cursor"])
        sample_n = min(rc, 20000)
        Xs, Ms, Ls, Ts = _load_slice(sd, dim, 0, sample_n)
        fnames = list(STATE_FEATURE_NAMES) if dim == 280 else [f"ctu13_f{i:02d}" for i in range(dim)]
        fq = audit_feature_matrix(Xs, Ms, feature_names=fnames)
        feature_quality[sub] = fq

        # Timestamp spacing inside first session
        s0 = cp["sessions"][0]
        _, _, _, ts0 = _load_slice(sd, dim, int(s0["start_row"]), min(int(s0["end_row"]), int(s0["start_row"]) + 2000))
        diffs = np.diff(ts0) if len(ts0) > 1 else np.array([0.0])
        datasets_meta[sub] = {
            "domain": cp["domain"],
            "rows": rc,
            "dim": dim,
            "sessions": len(cp["sessions"]),
            "time_unit": s0.get("time_unit"),
            "dt_bin_sec": s0.get("dt_bin_sec"),
            "median_dt": round(float(np.median(diffs)), 4),
            "p95_dt": round(float(np.percentile(diffs, 95)), 4),
            "zero_dt_frac": round(float(np.mean(diffs == 0.0)), 4),
            "usable_dims": fq["usable_non_constant_dims"],
            "constant_dims": fq["constant_dims_count"],
            "non_finite_sample": fq["non_finite_count"],
            "checkpoint_sha256": _sha256_file(sd / "checkpoint.json")[:16],
        }
        seq_counts = {}
        for ctx in SUPPORTED_CONTEXTS:
            for k in SUPPORTED_HORIZONS:
                idx = build_lazy_window_indices(cp["sessions"], context_len=ctx, horizon=k, stride=1)
                seq_counts[f"ctx{ctx}_k{k}"] = len(idx)
        seq_manifest[sub] = seq_counts
        print(f"[9.9B] {sub}: rows={rc:,} dim={dim} usable={fq['usable_non_constant_dims']} const={fq['constant_dims_count']} non_finite={fq['non_finite_count']} ctx8_k1={seq_counts['ctx8_k1']:,}")

    # 3. Leakage checks (1 positive clean + 5 negative controlled fixtures!)
    s_a = MAT_ROOT / "stage_a_cic2017_280d"
    cp_a = json.loads((s_a / "checkpoint.json").read_text(encoding="utf-8"))
    mon = next(s for s in cp_a["sessions"] if s["session_id"] == "CIC17_Monday-WorkingHours")
    tue = next(s for s in cp_a["sessions"] if s["session_id"] == "CIC17_Tuesday-WorkingHours")
    wed = next(s for s in cp_a["sessions"] if s["session_id"] == "CIC17_Wednesday-workingHours")

    leak_clean = detect_temporal_leakage(
        list(range(mon["start_row"], mon["start_row"] + 6000)),
        list(range(tue["start_row"], tue["start_row"] + 3000)),
        list(range(wed["start_row"], wed["start_row"] + 3000)),
        train_input_max=mon["start_row"] + 5999, val_input_min=tue["start_row"],
        val_input_max=tue["start_row"] + 2999, test_input_min=wed["start_row"],
        scaler_fit_partition="train", threshold_tuned_on="val", cross_session_windows=0,
    )
    neg_tests = {
        "shared_target": detect_temporal_leakage([1, 2, 3], [3, 4], [5, 6], train_input_max=2, val_input_min=4, val_input_max=4, test_input_min=5),
        "temporal_overlap": detect_temporal_leakage([1, 2, 10], [11, 12], [20, 21], train_input_max=9, val_input_min=8, val_input_max=11, test_input_min=20),
        "scaler_leakage": detect_temporal_leakage([1, 2], [3, 4], [5, 6], train_input_max=1, val_input_min=3, val_input_max=3, test_input_min=5, scaler_fit_partition="all"),
        "test_threshold_leak": detect_temporal_leakage([1, 2], [3, 4], [5, 6], train_input_max=1, val_input_min=3, val_input_max=3, test_input_min=5, threshold_tuned_on="test"),
        "cross_session": detect_temporal_leakage([1, 2], [3, 4], [5, 6], train_input_max=1, val_input_min=3, val_input_max=3, test_input_min=5, cross_session_windows=2),
    }
    leak_report = {"clean_split": leak_clean, "negative_fixtures_all_caught": all(not v["leakage_clean"] for v in neg_tests.values()), "negative_fixtures": neg_tests}
    print("[LEAKAGE] clean:", leak_clean["leakage_clean"], "| neg_all_caught:", leak_report["negative_fixtures_all_caught"])

    # 4. Phase 9.9C forecasting baselines on CIC-IDS2017 280-D (Monday train -> Tuesday val -> Wednesday test)
    X_tr_raw, _, _, _ = _load_slice(s_a, 280, mon["start_row"], mon["start_row"] + 6000)
    X_va_raw, _, _, _ = _load_slice(s_a, 280, tue["start_row"], tue["start_row"] + 3000)
    X_te_raw, _, _, _ = _load_slice(s_a, 280, wed["start_row"], wed["start_row"] + 3000)
    scaler_cic, scaler_meta = fit_train_only_scaler(X_tr_raw, method="robust", clip_abs=10.0)
    joblib.dump(scaler_cic, str(RES_ROOT / "candidate_scalers" / "cic17_280d_robust_p99b.joblib"))
    X_tr = apply_frozen_scaler(scaler_cic, X_tr_raw)
    X_va = apply_frozen_scaler(scaler_cic, X_va_raw)
    X_te = apply_frozen_scaler(scaler_cic, X_te_raw)
    const_mask_tr = np.std(X_tr, axis=0) < 1e-8
    train_naive_mae = float(np.mean(np.abs(X_tr[1:] - X_tr[:-1])))
    seasonal_cic = check_seasonal_support(X_tr, candidate_period=12)

    horizon_metrics: list[dict[str, Any]] = []
    ridge_artifact_info: dict[str, Any] = {}
    k1_feature_err_vec = None

    for k in SUPPORTED_HORIZONS:
        preds = forecast_baselines_horizon(X_tr, X_te, horizon=k, roll_window=8, ewma_alpha=0.3)
        y_t = preds["y_true"]
        y_b0 = preds["B0_Persistence"]
        for name in ("B0_Persistence", "B1_ExpandingMean", "B2_RollingMean", "B3_RollingMedian", "B4_EWMA"):
            m = compute_forecast_metrics(y_t, preds[name], y_b0, train_naive_mae=train_naive_mae, constant_mask=const_mask_tr)
            horizon_metrics.append({"dataset": "CIC17_280D_Wed", "model": name, "horizon": k, **m})

        # B6 Ridge Direct & Residual Delta
        for is_res, label in ((False, "B6_RidgeDirect"), (True, "B6_RidgeResidual")):
            rf = fit_eval_ridge_forecast(X_tr, X_va, X_te, horizon=k, residual=is_res)
            m = compute_forecast_metrics(rf["y_test"], rf["pred_test"], rf["persist_test"], train_naive_mae=train_naive_mae, constant_mask=const_mask_tr)
            horizon_metrics.append({"dataset": "CIC17_280D_Wed", "model": label, "horizon": k, "selected_alpha": rf["selected_alpha"], "train_ms": rf["train_ms"], "infer_ms": rf["infer_ms"], **m})
            if k == 1 and is_res:
                rp = RES_ROOT / "candidate_models" / "b6_ridge_residual_k1_cic17.joblib"
                joblib.dump(rf["model"], str(rp))
                reloaded = joblib.load(str(rp))
                p_rel = rf["persist_test"][:64] + reloaded.predict(rf["persist_test"][:64])
                diff = float(np.max(np.abs(rf["pred_test"][:64] - p_rel)))
                ridge_artifact_info = {
                    "path": str(rp), "sha256": _sha256_file(rp), "size_bytes": rp.stat().st_size,
                    "selected_alpha": rf["selected_alpha"], "reload_max_abs_diff": diff, "reload_ok": bool(diff < 1e-6),
                }
                k1_feature_err_vec = np.mean(np.abs(rf["y_test"] - rf["pred_test"]), axis=0)
        print(f"[9.9C CIC17] K={k} done | B0_MAE={horizon_metrics[-7]['mae']} | B6_Res_MAE={horizon_metrics[-1]['mae']} ({horizon_metrics[-1]['improvement_vs_persistence_mae_pct']}%) | MASE={horizon_metrics[-1]['mase']}")

    # Top feature error attribution (K=1 Ridge Residual)
    top_err_order = np.argsort(-k1_feature_err_vec)[:15]
    top_feature_errors = [
        {"index": int(i), "feature": STATE_FEATURE_NAMES[int(i)], "mae": round(float(k1_feature_err_vec[int(i)]), 6), "constant_in_train": bool(const_mask_tr[int(i)])}
        for i in top_err_order
    ]

    # 5. External generalization: CIC-IDS2017 -> CSE-CIC-IDS2018 (frozen Monday-2017 scaler!)
    s_b = MAT_ROOT / "stage_b_cse2018_30sbins_280d"
    cp_b = json.loads((s_b / "checkpoint.json").read_text(encoding="utf-8"))
    cse_s = next(s for s in cp_b["sessions"] if s["session_id"] == "CSE18_Wednesday-14-02-2018")
    X_cse_raw, _, _, _ = _load_slice(s_b, 280, cse_s["start_row"], cse_s["end_row"])
    X_cse = apply_frozen_scaler(scaler_cic, X_cse_raw)
    ridge_k1 = joblib.load(ridge_artifact_info["path"])
    ext_pred = X_cse[:-1] + ridge_k1.predict(X_cse[:-1])
    ext_metrics = compute_forecast_metrics(X_cse[1:], ext_pred, X_cse[:-1], train_naive_mae=train_naive_mae, constant_mask=const_mask_tr)

    # 6. Independent CTU-13 65-D multi-horizon evaluation
    s_c = MAT_ROOT / "stage_c_ctu13_65d"
    cp_c = json.loads((s_c / "checkpoint.json").read_text(encoding="utf-8"))
    sc3 = next(s for s in cp_c["sessions"] if s["session_id"] == "CTU13_scenario_3")
    sc1 = next(s for s in cp_c["sessions"] if s["session_id"] == "CTU13_scenario_1")
    sc2 = next(s for s in cp_c["sessions"] if s["session_id"] == "CTU13_scenario_2")
    c_tr_r, _, _, _ = _load_slice(s_c, 65, sc3["start_row"], sc3["start_row"] + 2500)
    c_va_r, _, _, _ = _load_slice(s_c, 65, sc1["start_row"], sc1["end_row"])
    c_te_r, _, _, _ = _load_slice(s_c, 65, sc2["start_row"], sc2["end_row"])
    sc_ctu, _ = fit_train_only_scaler(c_tr_r, method="robust")
    c_tr, c_va, c_te = apply_frozen_scaler(sc_ctu, c_tr_r), apply_frozen_scaler(sc_ctu, c_va_r), apply_frozen_scaler(sc_ctu, c_te_r)
    ctu_naive = float(np.mean(np.abs(c_tr[1:] - c_tr[:-1])))
    seasonal_ctu = check_seasonal_support(c_tr, candidate_period=12)
    ctu_k1 = fit_eval_ridge_forecast(c_tr, c_va, c_te, horizon=1, residual=True)
    ctu_k1_m = compute_forecast_metrics(ctu_k1["y_test"], ctu_k1["pred_test"], ctu_k1["persist_test"], train_naive_mae=ctu_naive)

    # 7. Session-level reliability across 4 CIC-IDS2017 sessions (frozen scaler + K=1 Ridge Residual)
    session_rel = []
    for sid in ("CIC17_Tuesday-WorkingHours", "CIC17_Wednesday-workingHours", "CIC17_Thursday-WorkingHours-Morning-WebAttacks", "CIC17_Friday-WorkingHours-Afternoon-DDos"):
        ss = next(s for s in cp_a["sessions"] if s["session_id"] == sid)
        Xs_r, _, _, _ = _load_slice(s_a, 280, ss["start_row"], ss["start_row"] + min(2000, ss["end_row"] - ss["start_row"]))
        Xs = apply_frozen_scaler(scaler_cic, Xs_r)
        ps = Xs[:-1] + ridge_k1.predict(Xs[:-1])
        ms = compute_forecast_metrics(Xs[1:], ps, Xs[:-1], train_naive_mae=train_naive_mae)
        session_rel.append({"session": sid, "n": len(Xs), "mae": ms["mae"], "persistence_mae": ms["persistence_mae"], "improvement_mae_pct": ms["improvement_vs_persistence_mae_pct"], "mase": ms["mase"]})

    # 8. Phase 9.9D neural config math (NO training!)
    neural_cfgs = estimate_phase9_9d_neural_configs(input_dim=280, context_len=16, batch_size=16)

    rss_mb = round(psutil.Process(os.getpid()).memory_info().rss / (1024**2), 2)
    dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    summary = {
        "phase": "9.9B-9.9C",
        "correlation_fix_comparison": corr_fix,
        "datasets": datasets_meta,
        "feature_quality": feature_quality,
        "sequence_manifest": seq_manifest,
        "splits": {
            "cic17_280d": {"train": "Monday[0:6000]", "val": "Tuesday[0:3000]", "test": "Wednesday[0:3000]", "train_naive_mae": round(train_naive_mae, 6)},
            "cse18_external": {"session": "CSE18_Wednesday-14-02-2018", "n": len(X_cse)},
            "ctu13_65d": {"train": "scenario_3[0:2500]", "val": "scenario_1", "test": "scenario_2", "train_naive_mae": round(ctu_naive, 6)},
        },
        "scaler_meta": scaler_meta,
        "leakage_audit": leak_report,
        "seasonal_checks": {"cic17_280d": seasonal_cic, "ctu13_65d": seasonal_ctu},
        "horizon_metrics": horizon_metrics,
        "ridge_artifact": ridge_artifact_info,
        "top_feature_errors": top_feature_errors,
        "external_generalization": {"dataset": "CSE18_Wednesday-14-02-2018", "horizon": 1, "model": "B6_RidgeResidual", **ext_metrics},
        "ctu13_k1_ridge": ctu_k1_m,
        "session_reliability": session_rel,
        "neural_training_configs_9_9d": neural_cfgs,
        "benchmark": {"duration_ms": dur_ms, "peak_rss_mb": rss_mb, "gpu_used": False},
    }
    out_p = RES_ROOT / "manifests" / "phase9_9bc_results.json"
    out_p.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    Path(r"C:\Users\prati\.gemini\antigravity\brain\417dad7f-df6b-46c9-917d-3cbc8539d668\scratch\phase9_9bc_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[DONE] Phase 9.9B/9.9C complete in {dur_ms}ms | RSS={rss_mb}MB | saved {out_p}")


if __name__ == "__main__":
    main()
