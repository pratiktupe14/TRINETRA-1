"""TRINETRA Phase 6.6.2 — Offline Corrective Validation, Benchmark & Chart Generation."""

from __future__ import annotations

import csv
import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "configs"))

from shield_rca.forecasting_research.memmap_streaming import MemmapStateStore
from shield_rca.streaming.realtime_flow_aggregator import RealtimeFlowAggregator
from shield_rca.telemetry.flow_features import MIN_STABLE_FLOW_DURATION_US, extract_flow_features, stabilize_flow_feature_dict
from shield_rca.telemetry.pcap_parser import RawPacketRecord
from shield_rca.world_model.inference_preprocessor import (
    CandidateInferencePreprocessor,
    build_model_preprocessing_compatibility_matrix,
)
from shield_rca.world_model.research_registry import ResearchModelRegistry
from shield_rca.world_model.service import PredictiveService
from shield_rca.world_model.shadow_intelligence_service import ShadowIntelligenceService

TMP_661 = Path("D:/TRINETRA/tmp/phase6_6_1_30min")
TMP_662 = Path("D:/TRINETRA/tmp/phase6_6_2_offline")
CHARTS_DIR = REPO_ROOT / "artifacts" / "phase6_6_2_charts"

OUT_COMPAT_CSV = REPO_ROOT / "TRINETRA_MODEL_PREPROCESSING_COMPATIBILITY_MATRIX.csv"
OUT_OOD_JSON = REPO_ROOT / "TRINETRA_OOD_AND_UNCERTAINTY_VALIDATION.json"
OUT_BEFORE_AFTER_JSON = REPO_ROOT / "TRINETRA_BEFORE_AFTER_MODEL_EVALUATION.json"
OUT_BENCH_CSV = REPO_ROOT / "TRINETRA_WORLD_MODEL_RELIABILITY_BENCHMARK.csv"


def _compute_ece(probs: np.ndarray, labels: np.ndarray, n_bins: int = 10) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = max(1, len(probs))
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (probs >= lo) & (probs <= hi if i == n_bins - 1 else probs < hi)
        if np.any(mask):
            ece += (np.sum(mask) / n) * abs(float(np.mean(labels[mask])) - float(np.mean(probs[mask])))
    return round(float(ece), 6)


def _cls_metrics(probs: np.ndarray, labels: np.ndarray, thr: float = 0.60) -> dict[str, Any]:
    y = (np.asarray(labels) > 0).astype(int)
    p = np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)
    pred = (p >= thr).astype(int)
    tp = int(np.sum((pred == 1) & (y == 1)))
    fp = int(np.sum((pred == 1) & (y == 0)))
    tn = int(np.sum((pred == 0) & (y == 0)))
    fn = int(np.sum((pred == 0) & (y == 1)))
    has_both = len(np.unique(y)) >= 2
    return {
        "n": int(len(y)),
        "positives": int(np.sum(y)),
        "negatives": int(np.sum(1 - y)),
        "roc_auc": round(float(roc_auc_score(y, p)), 4) if has_both else None,
        "pr_auc": round(float(average_precision_score(y, p)), 4) if has_both else None,
        "brier": round(float(brier_score_loss(y, p)), 4),
        "ece_10bin": _compute_ece(p, y),
        "fpr_at_0_60": round(fp / max(fp + tn, 1), 4),
        "recall_at_0_60": round(tp / max(tp + fn, 1), 4),
        "mean_prob": round(float(np.mean(p)), 4),
    }


def main() -> None:
    TMP_662.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    reg = ResearchModelRegistry(REPO_ROOT)

    # 1. Compatibility Matrix CSV (18 Models)
    mat_rows = build_model_preprocessing_compatibility_matrix(reg)
    with OUT_COMPAT_CSV.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(mat_rows[0].keys()))
        w.writeheader()
        w.writerows(mat_rows)

    # 2. Micro-Duration Flow Rate Stabilization Edge-Case Audit
    zero_pkt = RawPacketRecord(1700000000.0, "10.0.0.1", "10.0.0.2", 5000, 443, 6, 1360, 1300, 0x10, 4)
    nano_pkt_2 = RawPacketRecord(1700000000.0 + 1e-12, "10.0.0.2", "10.0.0.1", 443, 5000, 6, 60, 0, 0x10, 4)
    real_pkt_2 = RawPacketRecord(1700000000.05, "10.0.0.2", "10.0.0.1", 443, 5000, 6, 60, 0, 0x10, 4)

    agg_legacy = RealtimeFlowAggregator(idle_timeout_s=1.0)
    agg_legacy.process_packet(zero_pkt)
    f_zero = agg_legacy.flush_all()[0]

    agg_nano = RealtimeFlowAggregator(idle_timeout_s=1.0)
    agg_nano.process_packet(zero_pkt)
    agg_nano.process_packet(nano_pkt_2)
    f_nano = agg_nano.flush_all()[0]

    agg_norm = RealtimeFlowAggregator(idle_timeout_s=1.0)
    agg_norm.process_packet(zero_pkt)
    agg_norm.process_packet(real_pkt_2)
    f_norm = agg_norm.flush_all()[0]

    flow_stability_audit = {
        "single_pkt_legacy_bps": round(float(f_zero.features_dict["flow_bytes_per_s"]), 2),
        "single_pkt_stabilized_bps": round(float(f_zero.features_dict["flow_bytes_per_s_stabilized"]), 2),
        "sub_us_legacy_bps": round(float(f_nano.features_dict["flow_bytes_per_s"]), 2),
        "sub_us_stabilized_bps": round(float(f_nano.features_dict["flow_bytes_per_s_stabilized"]), 2),
        "normal_50ms_legacy_bps": round(float(f_norm.features_dict["flow_bytes_per_s"]), 2),
        "normal_50ms_stabilized_bps": round(float(f_norm.features_dict["flow_bytes_per_s_stabilized"]), 2),
        "production_50ms_invariant": bool(np.allclose(f_norm.canonical_vector, f_norm.experimental_vector, rtol=1e-4)),
    }

    # 3. Replay Phase 6.6.1 811 Live Wi-Fi States through Corrected Phase 6.6.2 Service (Diagnostic Only)
    metrics_661 = json.loads((REPO_ROOT / "TRINETRA_30_MINUTE_LIVE_METRICS.json").read_text(encoding="utf-8"))
    states_661 = np.load(TMP_661 / "captured_states_all.npz")["states"].astype(np.float32)
    ts_661 = np.load(TMP_661 / "captured_states_all.npz")["timestamps"]

    db_live_after = TMP_662 / "shadow_live_after.db"
    if db_live_after.exists():
        db_live_after.unlink()
    svc_after = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=db_live_after, enabled=True, microbatch_size=32)

    # Also prove Production best_model.pt exact invariance across first 50 states
    prod_svc = PredictiveService()
    prod_before = [prod_svc.execute_from_state(current_state=s, horizons=[1])["forecast_horizons"][0]["risk_estimate"]["risk_score"] for s in states_661[:50]]

    after_live_res: list[dict[str, Any]] = []
    # Keep live_metadata factual from Phase 6.6.1 Wi-Fi session
    live_meta = {"ipv6_fraction": 0.5234, "nat64_fraction": 0.292, "udp_fraction": 0.399}
    for i in range(0, len(states_661), 32):
        chunk = [states_661[j] for j in range(i, min(i + 32, len(states_661)))]
        tchunk = [float(ts_661[j]) for j in range(i, min(i + 32, len(states_661)))]
        jobs = [
            {
                "state_input": w,
                "domain": "live_280d",
                "replay_session_id": "MON-6C84784925-AFTER",
                "source_dataset": "live:Wi-Fi",
                "observation_ts": t,
                "live_metadata": live_meta,
            }
            for w, t in zip(chunk, tchunk)
        ]
        after_live_res.extend(svc_after._evaluate_microbatch_same_domain(jobs))

    prod_after = [prod_svc.execute_from_state(current_state=s, horizons=[1])["forecast_horizons"][0]["risk_estimate"]["risk_score"] for s in states_661[:50]]
    prod_max_diff = float(np.max(np.abs(np.asarray(prod_before) - np.asarray(prod_after))))

    after_probs = [float(r["current_attack_prob"]) for r in after_live_res]
    after_stats = [float(r["explanation"]["statistical_baseline"]["statistical_anomaly_score"]) for r in after_live_res]
    after_disagree = [float(r["model_disagreement"]) for r in after_live_res]
    after_rel = [float(r["evidence_reliability"]) for r in after_live_res]
    after_ood_scores = [float(r["explanation"]["ood_score"]) for r in after_live_res]
    after_dcomps = [float(r["explanation"]["domain_compatibility"]) for r in after_live_res]
    after_alerts = Counter(r["alert_recommendation"] for r in after_live_res)
    after_compats = Counter(r["explanation"]["compatibility_status"] for r in after_live_res)
    after_abstain_cnt = sum(1 for r in after_live_res if r["abstention_status"])
    after_ood_cnt = sum(1 for r in after_live_res if r["explanation"]["ood_detected"])
    after_haz_none = all(r["hazard_30s"] is None and r["hazard_300s"] is None and r["future_attack_prob"] is None for r in after_live_res)

    # 4. Evaluate Labeled Benchmark Holdouts (CIC-17 test_anc & CSE-18 unseen_test_anc)
    mat_root = Path("D:/TRINETRA/phase6_2_materialized")
    # Stage A CIC-17
    store_a = MemmapStateStore(mat_root / "stage_a_cic2017_280d", "DomainA_CIC17_280D", 280, 283052)
    views_a = store_a.read_views()
    test_anc_17 = np.load(mat_root / "prepared/d1_cic17/test_anc.npy")
    # Balanced sample of 500 anchors (>=7 for context) from CIC-17 known test_anc
    valid_17 = test_anc_17[test_anc_17 >= 7]
    pos_17 = valid_17[views_a["labels"][valid_17] > 0]
    neg_17 = valid_17[views_a["labels"][valid_17] == 0]
    rng = np.random.default_rng(662)
    idx_17 = np.concatenate([
        pos_17[np.linspace(0, len(pos_17) - 1, min(250, len(pos_17)), dtype=int)],
        neg_17[np.linspace(0, len(neg_17) - 1, min(250, len(neg_17)), dtype=int)],
    ])
    rng.shuffle(idx_17)
    raw_seqs_17 = np.stack([views_a["states"][k - 7 : k + 1] for k in idx_17], axis=0)
    mask_seqs_17 = np.stack([views_a["masks"][k - 7 : k + 1] for k in idx_17], axis=0)
    y_17 = views_a["labels"][idx_17]

    # Run corrected ShadowIntelligenceService on CIC-17 raw windows
    db_c17 = TMP_662 / "shadow_c17.db"
    if db_c17.exists():
        db_c17.unlink()
    svc_c17 = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=db_c17, enabled=True, microbatch_size=32)
    jobs_17 = [
        {"state_input": raw_seqs_17[i], "obs_mask": mask_seqs_17[i], "domain": "cic17", "replay_session_id": "BENCH_C17", "source_dataset": "cic17_test_anc", "observation_ts": None}
        for i in range(len(idx_17))
    ]
    res_17_after = []
    for i in range(0, len(jobs_17), 32):
        res_17_after.extend(svc_c17._evaluate_microbatch_same_domain(jobs_17[i : i + 32]))
    p_17_after = np.array([r["current_attack_prob"] for r in res_17_after], dtype=np.float64)

    # Compare against raw unscaled E1 on same CIC-17 windows (pre-6.6.2 omission)
    mod_e1, _ = svc_c17._load_model_cached("E1_cic17_fusion")
    with torch.inference_mode():
        p_17_raw = torch.sigmoid(mod_e1.forward_multitask(torch.from_numpy(raw_seqs_17), torch.from_numpy(mask_seqs_17), torch.tensor([[0.333, 0.0, 1.0, 0.65]] * len(idx_17), dtype=torch.float32), torch.zeros(len(idx_17))).get("curr_attack_logit")).numpy().reshape(-1)

    cic17_before = _cls_metrics(p_17_raw, y_17)
    cic17_after = _cls_metrics(p_17_after, y_17)

    # Stage B CSE-18 unseen_test_anc
    store_b = MemmapStateStore(mat_root / "stage_b_cse2018_30sbins_280d", "DomainA_CSE18_280D", 280, 10569)
    views_b = store_b.read_views()
    utest_18 = np.load(mat_root / "prepared/d2_cse18/unseen_test_anc.npy")
    valid_18 = utest_18[utest_18 >= 7]
    pos_18 = valid_18[views_b["labels"][valid_18] > 0]
    neg_18 = valid_18[views_b["labels"][valid_18] == 0]
    idx_18 = np.concatenate([
        pos_18[np.linspace(0, len(pos_18) - 1, min(200, len(pos_18)), dtype=int)],
        neg_18[np.linspace(0, len(neg_18) - 1, min(200, len(neg_18)), dtype=int)],
    ])
    rng.shuffle(idx_18)
    raw_seqs_18 = np.stack([views_b["states"][k - 7 : k + 1] for k in idx_18], axis=0)
    mask_seqs_18 = np.stack([views_b["masks"][k - 7 : k + 1] for k in idx_18], axis=0)
    y_18 = views_b["labels"][idx_18]

    db_c18 = TMP_662 / "shadow_c18.db"
    if db_c18.exists():
        db_c18.unlink()
    svc_c18 = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=db_c18, enabled=True, microbatch_size=32)
    jobs_18 = [
        {"state_input": raw_seqs_18[i], "obs_mask": mask_seqs_18[i], "domain": "cse18", "replay_session_id": "BENCH_CSE18", "source_dataset": "cse18_unseen", "observation_ts": float(views_b["timestamps"][idx_18[i]])}
        for i in range(len(idx_18))
    ]
    res_18_after = []
    for i in range(0, len(jobs_18), 32):
        res_18_after.extend(svc_c18._evaluate_microbatch_same_domain(jobs_18[i : i + 32]))
    p_18_after = np.array([r["current_attack_prob"] for r in res_18_after], dtype=np.float64)
    mod_e2, _ = svc_c18._load_model_cached("E2_domain_aware_joint_ep1")
    with torch.inference_mode():
        p_18_raw = torch.sigmoid(mod_e2.forward_multitask(torch.from_numpy(raw_seqs_18), torch.from_numpy(mask_seqs_18), torch.tensor([[0.667, 0.5, 1.0, 1.0]] * len(idx_18), dtype=torch.float32), torch.full((len(idx_18),), 30.0)).get("curr_attack_logit")).numpy().reshape(-1)
    cse18_before = _cls_metrics(p_18_raw, y_18)
    cse18_after = _cls_metrics(p_18_after, y_18)

    # 5. Task 7 Burst Coverage & Throughput Benchmark (Replaying burst workload of 1,500 states into queue max=64)
    def _run_queue_replay(mb_size: int, n_windows: int = 1500, pace_delay_s: float = 0.008) -> dict[str, Any]:
        qdb = TMP_662 / f"q_bench_mb{mb_size}.db"
        if qdb.exists():
            qdb.unlink()
        s = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=qdb, enabled=True, max_queue_size=64, microbatch_size=mb_size)
        # Warm cache with 1 call so benchmark measures steady-state throughput like Phase 6.6.1
        s.evaluate_sync(state_input=states_661[0], domain="live_280d", replay_session_id="WARM", observation_ts=1700000000.0)
        s.total_requests = 0
        s.completed_predictions = 0
        s.dropped_queue_full = 0
        s._latencies_ms.clear()

        t_b0 = time.perf_counter()
        for k in range(n_windows):
            vec = states_661[k % len(states_661)]
            s.observe_replay_window_nonblocking(state_vector=vec, replay_session_id="BURST-BENCH", domain="live_280d", observation_ts=1700000000.0 + k)
            # Burst profile: 80% slow/steady + 20% 50+ win/sec rapid burst (~125 windows/s for brief intervals)
            if (k % 100) < 25:
                time.sleep(0.002)
            else:
                time.sleep(pace_delay_s)
        s._queue.join()
        wall_s = time.perf_counter() - t_b0
        st = s.get_status()
        s.disable()
        return {
            "microbatch_size": mb_size,
            "submitted_windows": n_windows,
            "completed_predictions": st["completed_predictions"],
            "dropped_queue_full": st["dropped_queue_full"],
            "coverage_pct": st["coverage_pct"],
            "wall_time_s": round(wall_s, 3),
            "throughput_states_per_s": round(st["completed_predictions"] / max(wall_s, 1e-4), 2),
            "latency_p50_ms": st["latency_p50_ms"],
            "latency_p95_ms": st["latency_p95_ms"],
            "latency_p99_ms": st["latency_p99_ms"],
        }

    q_seq = _run_queue_replay(mb_size=1, n_windows=600)
    q_opt = _run_queue_replay(mb_size=32, n_windows=1500)

    # 6. Write OOD/Uncertainty JSON & Before/After JSON & Benchmark CSV
    ood_report = {
        "phase": "6.6.2_ood_and_uncertainty_validation",
        "unlabeled_live_states_evaluated": len(after_live_res),
        "live_compatibility_distribution": dict(after_compats),
        "live_alert_distribution": dict(after_alerts),
        "ood_detected_count": after_ood_cnt,
        "ood_detected_fraction": round(after_ood_cnt / max(len(after_live_res), 1), 4),
        "abstention_count": after_abstain_cnt,
        "abstention_fraction": round(after_abstain_cnt / max(len(after_live_res), 1), 4),
        "wallclock_hazards_disabled_all_none": after_haz_none,
        "ood_score_mean": round(float(np.mean(after_ood_scores)), 4),
        "domain_compatibility_mean": round(float(np.mean(after_dcomps)), 4),
        "statistical_anomaly_mean": round(float(np.mean(after_stats)), 4),
        "model_disagreement_mean": round(float(np.mean(after_disagree)), 4),
        "evidence_reliability_mean": round(float(np.mean(after_rel)), 4),
        "flow_rate_stabilization_audit": flow_stability_audit,
        "production_invariance_max_abs_diff": prod_max_diff,
    }
    OUT_OOD_JSON.write_text(json.dumps(ood_report, indent=2), encoding="utf-8")

    before_after = {
        "phase": "6.6.2_before_after_model_evaluation",
        "diagnostic_live_wifi_811_states_unlabeled": {
            "note": "Diagnostic comparison only (unlabeled consumer Wi-Fi session MON-6C84784925; NOT an independent labeled test set).",
            "before_phase_6_6_1_recorded": {
                "curr_prob_mean": metrics_661["world_model_280d_and_shadow"]["shadow_curr_prob_mean"],
                "curr_prob_max": metrics_661["world_model_280d_and_shadow"]["shadow_curr_prob_max"],
                "high_risk_warnings": 4139,
                "total_stored": 4315,
                "high_risk_warning_fraction": round(4139 / 4315, 4),
                "abstention_fraction": round(111 / 4315, 4),
                "queue_coverage_pct": round(4315 / 7478 * 100.0, 2),
                "latency_p50_ms": metrics_661["world_model_280d_and_shadow"]["shadow_latency_p50_ms"],
                "latency_p95_ms": metrics_661["world_model_280d_and_shadow"]["shadow_latency_p95_ms"],
                "latency_p99_ms": metrics_661["world_model_280d_and_shadow"]["shadow_latency_p99_ms"],
            },
            "after_phase_6_6_2_corrected": {
                "curr_prob_mean": round(float(np.mean(after_probs)), 4),
                "curr_prob_max": round(float(np.max(after_probs)), 4),
                "statistical_anomaly_mean": round(float(np.mean(after_stats)), 4),
                "model_disagreement_mean": round(float(np.mean(after_disagree)), 4),
                "high_risk_warnings": int(after_alerts.get("High-risk warning", 0)),
                "high_risk_warning_fraction": round(after_alerts.get("High-risk warning", 0) / max(len(after_live_res), 1), 4),
                "abstention_count": after_abstain_cnt,
                "abstention_fraction": round(after_abstain_cnt / max(len(after_live_res), 1), 4),
                "wallclock_hazards_all_none": after_haz_none,
            },
        },
        "labeled_benchmark_cicids2017_test_anc": {
            "before_unscaled_raw_e1": cic17_before,
            "after_phase_6_6_2_corrected": cic17_after,
        },
        "labeled_benchmark_cse_cicids2018_unseen_anc": {
            "before_unscaled_raw_e2": cse18_before,
            "after_phase_6_6_2_corrected": cse18_after,
        },
        "queue_replay_benchmark": {
            "sequential_microbatch_1": q_seq,
            "optimized_microbatch_32": q_opt,
        },
        "production_output_invariance_max_diff": prod_max_diff,
    }
    OUT_BEFORE_AFTER_JSON.write_text(json.dumps(before_after, indent=2), encoding="utf-8")

    bench_rows = [
        {
            "configuration": "Phase_6_6_1_Recorded_Baseline_CPU_Seq1",
            "workload": "Live_WiFi_7478_states",
            "queue_max": 64,
            "microbatch_size": 1,
            "submitted": 7478,
            "completed": 4315,
            "dropped_shed": 3163,
            "coverage_pct": round(4315 / 7478 * 100.0, 2),
            "latency_p50_ms": metrics_661["world_model_280d_and_shadow"]["shadow_latency_p50_ms"],
            "latency_p95_ms": metrics_661["world_model_280d_and_shadow"]["shadow_latency_p95_ms"],
            "latency_p99_ms": metrics_661["world_model_280d_and_shadow"]["shadow_latency_p99_ms"],
            "throughput_states_s": "N/A_burst_variable",
        },
        {
            "configuration": "Phase_6_6_2_Sequential_Replay_CPU_mb1",
            "workload": "Recorded_Burst_Replay_600_states",
            "queue_max": 64,
            "microbatch_size": 1,
            "submitted": q_seq["submitted_windows"],
            "completed": q_seq["completed_predictions"],
            "dropped_shed": q_seq["dropped_queue_full"],
            "coverage_pct": q_seq["coverage_pct"],
            "latency_p50_ms": q_seq["latency_p50_ms"],
            "latency_p95_ms": q_seq["latency_p95_ms"],
            "latency_p99_ms": q_seq["latency_p99_ms"],
            "throughput_states_s": q_seq["throughput_states_per_s"],
        },
        {
            "configuration": "Phase_6_6_2_Optimized_Microbatch32_CPU",
            "workload": "Recorded_Burst_Replay_1500_states",
            "queue_max": 64,
            "microbatch_size": 32,
            "submitted": q_opt["submitted_windows"],
            "completed": q_opt["completed_predictions"],
            "dropped_shed": q_opt["dropped_queue_full"],
            "coverage_pct": q_opt["coverage_pct"],
            "latency_p50_ms": q_opt["latency_p50_ms"],
            "latency_p95_ms": q_opt["latency_p95_ms"],
            "latency_p99_ms": q_opt["latency_p99_ms"],
            "throughput_states_s": q_opt["throughput_states_per_s"],
        },
    ]
    with OUT_BENCH_CSV.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(bench_rows[0].keys()))
        w.writeheader()
        w.writerows(bench_rows)

    # 7. Generate 3 Empirical Phase 6.6.2 Charts
    plt.style.use("seaborn-v0_8-whitegrid")

    # Chart 1: Live Wi-Fi Before vs After Corrections
    fig, ax = plt.subplots(figsize=(9.5, 4.5), dpi=150)
    lbls = ["High-Risk Warning\nRate (%)", "Abstention\nRate (%)", "Mean Neural\nProb (x100)", "Mean Indep. Stat\nAnomaly (x100)"]
    b_vals = [
        before_after["diagnostic_live_wifi_811_states_unlabeled"]["before_phase_6_6_1_recorded"]["high_risk_warning_fraction"] * 100.0,
        before_after["diagnostic_live_wifi_811_states_unlabeled"]["before_phase_6_6_1_recorded"]["abstention_fraction"] * 100.0,
        before_after["diagnostic_live_wifi_811_states_unlabeled"]["before_phase_6_6_1_recorded"]["curr_prob_mean"] * 100.0,
        before_after["diagnostic_live_wifi_811_states_unlabeled"]["before_phase_6_6_1_recorded"]["curr_prob_mean"] * 100.0,  # prior self-echo stat_p = curr_prob
    ]
    a_vals = [
        before_after["diagnostic_live_wifi_811_states_unlabeled"]["after_phase_6_6_2_corrected"]["high_risk_warning_fraction"] * 100.0,
        before_after["diagnostic_live_wifi_811_states_unlabeled"]["after_phase_6_6_2_corrected"]["abstention_fraction"] * 100.0,
        before_after["diagnostic_live_wifi_811_states_unlabeled"]["after_phase_6_6_2_corrected"]["curr_prob_mean"] * 100.0,
        before_after["diagnostic_live_wifi_811_states_unlabeled"]["after_phase_6_6_2_corrected"]["statistical_anomaly_mean"] * 100.0,
    ]
    x = np.arange(len(lbls))
    w_bar = 0.35
    ax.bar(x - w_bar / 2, b_vals, w_bar, label="Before (Phase 6.6.1)", color="#dc2626")
    ax.bar(x + w_bar / 2, a_vals, w_bar, label="After (Phase 6.6.2 Corrected)", color="#059669")
    ax.set_xticks(x)
    ax.set_xticklabels(lbls)
    ax.set_ylim(0, 112)
    ax.set_ylabel("Percentage / Score x100")
    ax.set_title("Phase 6.6.2 Live Wi-Fi States (n=811): Preprocessing, Statistical Baseline & OOD Abstention")
    for xi, (bv, av) in enumerate(zip(b_vals, a_vals)):
        ax.text(xi - w_bar / 2, bv + 1.8, f"{bv:.1f}", ha="center", fontsize=8)
        ax.text(xi + w_bar / 2, av + 1.8, f"{av:.1f}", ha="center", fontsize=8)
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "01_preprocessing_before_after_live.png")
    plt.close(fig)

    # Chart 2: Shadow Queue Coverage & Per-State Latency
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.3), dpi=150)
    c_lbls = ["P6.6.1 Recorded\n(Seq mb=1)", "P6.6.2 Seq\n(mb=1)", "P6.6.2 Microbatch\n(mb=32)"]
    c_vals = [before_after["diagnostic_live_wifi_811_states_unlabeled"]["before_phase_6_6_1_recorded"]["queue_coverage_pct"], q_seq["coverage_pct"], q_opt["coverage_pct"]]
    ax1.bar(c_lbls, c_vals, color=["#dc2626", "#f59e0b", "#059669"], width=0.5)
    ax1.axhline(95.0, color="#1e293b", linestyle="--", label="95% Target Coverage")
    ax1.set_ylim(0, 110)
    ax1.set_ylabel("Shadow Queue Coverage (%)")
    ax1.set_title("Bounded Queue Coverage Under Burst Replay")
    ax1.legend(fontsize=8)
    for i, v in enumerate(c_vals):
        ax1.text(i, v + 2.0, f"{v:.1f}%", ha="center", fontsize=9, fontweight="bold")

    l_x = np.arange(3)
    seq_lats = [q_seq["latency_p50_ms"], q_seq["latency_p95_ms"], q_seq["latency_p99_ms"]]
    opt_lats = [q_opt["latency_p50_ms"], q_opt["latency_p95_ms"], q_opt["latency_p99_ms"]]
    ax2.bar(l_x - 0.18, seq_lats, 0.34, label="Sequential (mb=1)", color="#f59e0b")
    ax2.bar(l_x + 0.18, opt_lats, 0.34, label="Microbatch (mb=32)", color="#2563eb")
    ax2.set_xticks(l_x)
    ax2.set_xticklabels(["P50", "P95", "P99"])
    ax2.set_ylabel("Per-State Latency (ms)")
    ax2.set_title("Shadow Inference Latency Distribution")
    ax2.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "02_shadow_queue_coverage_and_latency.png")
    plt.close(fig)

    # Chart 3: Labeled Benchmarks CIC-17 & CSE-18 Before vs After
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.3), dpi=150)
    for ax, title, b_m, a_m in [
        (axes[0], "CIC-IDS2017 test_anc (n=500)", cic17_before, cic17_after),
        (axes[1], "CSE-CIC-IDS2018 unseen (n=400)", cse18_before, cse18_after),
    ]:
        m_lbls = ["ROC-AUC", "FPR@0.60", "Recall@0.60", "Brier", "10-Bin ECE"]
        b_arr = [b_m["roc_auc"] or 0, b_m["fpr_at_0_60"], b_m["recall_at_0_60"], b_m["brier"], b_m["ece_10bin"]]
        a_arr = [a_m["roc_auc"] or 0, a_m["fpr_at_0_60"], a_m["recall_at_0_60"], a_m["brier"], a_m["ece_10bin"]]
        mx = np.arange(len(m_lbls))
        ax.bar(mx - 0.18, b_arr, 0.35, label="Before (Raw)", color="#dc2626")
        ax.bar(mx + 0.18, a_arr, 0.35, label="After (Preproc v2)", color="#059669")
        ax.set_xticks(mx)
        ax.set_xticklabels(m_lbls, rotation=15, fontsize=8)
        ax.set_ylim(0, 1.12)
        ax.set_title(title)
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "03_labeled_benchmark_reliability_metrics.png")
    plt.close(fig)

    print("[PHASE 6.6.2 OFFLINE VALIDATION COMPLETE]", json.dumps({
        "cic17_before": cic17_before,
        "cic17_after": cic17_after,
        "cse18_before": cse18_before,
        "cse18_after": cse18_after,
        "live_811_after": before_after["diagnostic_live_wifi_811_states_unlabeled"]["after_phase_6_6_2_corrected"],
        "queue_seq": q_seq,
        "queue_opt": q_opt,
        "prod_max_diff": prod_max_diff,
    }, indent=2))


if __name__ == "__main__":
    main()
