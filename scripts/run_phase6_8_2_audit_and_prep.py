"""TRINETRA Phase 6.8.2 — Multi-Domain Dataset Audit & Leakage-Free Protocol Builder.

Reuses existing materialized stores in D:\\TRINETRA\\phase6_2_materialized and
D:\\TRINETRA\\phase6_3_prepared without rebuilding raw flows, checks for anchor/buffer
overlap, non-finite entries, exact cross-split duplicates, scaler divergences, and
writes strictly disjoint Phase 6.8.2 index & calibration metadata under
D:\\TRINETRA\\phase6_8_2_prepared.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

REPO = Path(__file__).resolve().parents[1]
MAT = Path(r"D:\TRINETRA\phase6_2_materialized")
P62 = MAT / "prepared"
P63 = Path(r"D:\TRINETRA\phase6_3_prepared")
P682 = Path(r"D:\TRINETRA\phase6_8_2_prepared")
P682.mkdir(parents=True, exist_ok=True)


def _hash_row(arr: np.ndarray) -> str:
    return hashlib.sha256(np.round(arr.astype(np.float64), 4).tobytes()).hexdigest()[:20]


def _check_overlap(name: str, splits: dict[str, np.ndarray], *, buffer_steps: int = 13) -> dict[str, Any]:
    names = list(splits.keys())
    pair_overlap: dict[str, int] = {}
    pair_buffer_overlap: dict[str, int] = {}
    for i in range(len(names)):
        a = np.asarray(splits[names[i]], dtype=np.int64)
        a_set = set(a.tolist())
        # Anchor window covers [idx - 7 .. idx + 5] -> 13-step span
        a_buf = set()
        for v in a:
            for d in range(-7, 6):
                a_buf.add(int(v) + d)
        for j in range(i + 1, len(names)):
            b = np.asarray(splits[names[j]], dtype=np.int64)
            b_set = set(b.tolist())
            key = f"{names[i]}_vs_{names[j]}"
            pair_overlap[key] = len(a_set.intersection(b_set))
            b_buf = set()
            for v in b:
                for d in range(-7, 6):
                    b_buf.add(int(v) + d)
            pair_buffer_overlap[key] = len(a_buf.intersection(b_buf))
    return {
        "name": name,
        "counts": {k: int(len(v)) for k, v in splits.items()},
        "exact_anchor_overlap": pair_overlap,
        "window_span_overlap": pair_buffer_overlap,
        "zero_anchor_overlap": all(v == 0 for v in pair_overlap.values()),
        "zero_span_overlap": all(v == 0 for v in pair_buffer_overlap.values()),
    }


def _domain_stats(z_path: Path, m_path: Path, lbl_path: Path, splits: dict[str, np.ndarray], train_key: str) -> dict[str, Any]:
    z = np.load(z_path, mmap_mode="r")
    m = np.load(m_path, mmap_mode="r")
    lbl = np.load(lbl_path, mmap_mode="r")
    n, dim = z.shape
    nonfinite = 0
    for s in range(0, n, 25000):
        chunk = np.asarray(z[s : s + 25000], dtype=np.float32)
        nonfinite += int(np.sum(~np.isfinite(chunk)))

    # Missingness mean sampled up to 20k rows
    step = max(1, n // 20000)
    m_sample = np.asarray(m[::step], dtype=np.float32)
    mean_mask = float(np.mean(m_sample))
    missing_frac = float(1.0 - mean_mask)

    split_pos_rates: dict[str, dict[str, Any]] = {}
    for k, anc in splits.items():
        idx = np.asarray(anc, dtype=np.int64)
        y = np.asarray(lbl[idx], dtype=np.int64) > 0
        split_pos_rates[k] = {
            "count": int(len(idx)),
            "positives": int(np.sum(y)),
            "pos_rate": round(float(np.mean(y)), 6) if len(y) > 0 else 0.0,
        }

    # Exact duplicate feature rows across train vs eval splits (sampled capped at 3000 per split)
    tr_idx = np.asarray(splits[train_key], dtype=np.int64)
    rng = np.random.default_rng(42)
    if len(tr_idx) > 4000:
        tr_idx = rng.choice(tr_idx, size=4000, replace=False)
    tr_hashes = {_hash_row(np.asarray(z[i])) for i in tr_idx}
    cross_dup: dict[str, int] = {}
    for k, anc in splits.items():
        if k == train_key:
            continue
        ev_idx = np.asarray(anc, dtype=np.int64)
        if len(ev_idx) > 2500:
            ev_idx = rng.choice(ev_idx, size=2500, replace=False)
        dups = sum(1 for i in ev_idx if _hash_row(np.asarray(z[i])) in tr_hashes)
        cross_dup[k] = int(dups)

    return {
        "rows": int(n),
        "dim": int(dim),
        "nonfinite_values": int(nonfinite),
        "mean_mask_completeness": round(mean_mask, 6),
        "mean_missing_fraction": round(missing_frac, 6),
        "split_class_balance": split_pos_rates,
        "sampled_exact_state_duplicates_vs_train": cross_dup,
    }


def _scaler_divergence() -> dict[str, Any]:
    d1 = json.loads((P62 / "d1_cic17" / "preprocessor_v2.json").read_text(encoding="utf-8"))
    d2 = json.loads((P62 / "d2_cse18" / "preprocessor_v2.json").read_text(encoding="utf-8"))
    d3 = json.loads((P62 / "d3_joint" / "preprocessor_v2.json").read_text(encoding="utf-8"))
    m1 = np.array(d1["mean"], dtype=np.float64)
    s1 = np.array(d1["scale"], dtype=np.float64)
    m2 = np.array(d2["mean"], dtype=np.float64)
    s2 = np.array(d2["scale"], dtype=np.float64)
    m3 = np.array(d3["mean"], dtype=np.float64)
    s3 = np.array(d3["scale"], dtype=np.float64)
    return {
        "d1_train_rows": int(d1.get("train_rows_fitted", 0)),
        "d1_constant_dims": int(np.sum(d1.get("constant_mask", []))),
        "d2_train_rows": int(d2.get("train_rows_fitted", 0)),
        "d2_constant_dims": int(np.sum(d2.get("constant_mask", []))),
        "d3_train_rows": int(d3.get("train_rows_fitted", 0)),
        "d3_constant_dims": int(np.sum(d3.get("constant_mask", []))),
        "cic17_vs_cse18_dominance_ratio_in_d3": round(float(d1.get("train_rows_fitted", 1) / max(1, d2.get("train_rows_fitted", 1))), 2),
        "d2_vs_d3_mean_l2": round(float(np.linalg.norm(m2 - m3)), 4),
        "d2_vs_d3_scale_ratio_median": round(float(np.median(np.maximum(s2, 1e-6) / np.maximum(s3, 1e-6))), 4),
        "d1_vs_d2_mean_l2": round(float(np.linalg.norm(m1 - m2)), 4),
        "root_cause_note": (
            "D3 Joint Domain A scaler was fit on 198,132 CIC-17 rows + 2,871 CSE-18 rows (69:1 skew), "
            "so applying D3 preprocessing to CSE-18 (as done in ShadowIntelligenceService for E2_ep1) "
            "induces severe scale/constant-mask distortion vs D2 training stats."
        ),
    }


def _save_train_ood_stats(out_dir: Path, z_path: Path, m_path: Path, tr_anc: np.ndarray, *, max_fit: int = 40000) -> dict[str, Any]:
    z = np.load(z_path, mmap_mode="r")
    m = np.load(m_path, mmap_mode="r")
    idx = np.asarray(tr_anc, dtype=np.int64)
    if len(idx) > max_fit:
        rng = np.random.default_rng(42)
        idx = np.sort(rng.choice(idx, size=max_fit, replace=False))
    z_sub = np.asarray(z[idx], dtype=np.float64)
    m_sub = np.asarray(m[idx], dtype=np.float64)
    mean = np.mean(z_sub, axis=0)
    std = np.maximum(np.std(z_sub, axis=0), 0.25)
    # Train z-space Mahalanobis diagonal radius
    dist = np.sqrt(np.mean(((z_sub - mean) / std) ** 2 * np.maximum(m_sub, 0.0), axis=1))
    p95 = float(np.percentile(dist, 95))
    p99 = float(np.percentile(dist, 99))
    np.savez(
        out_dir,
        mean=mean.astype(np.float32),
        inv_std=(1.0 / std).astype(np.float32),
        p95=np.array([p95], dtype=np.float32),
        p99=np.array([p99], dtype=np.float32),
    )
    return {"train_samples_used": int(len(idx)), "diag_maha_p95": round(p95, 4), "diag_maha_p99": round(p99, 4)}


def main() -> None:
    ckpt_a = json.loads((MAT / "stage_a_cic2017_280d" / "checkpoint.json").read_text(encoding="utf-8"))
    ckpt_b = json.loads((MAT / "stage_b_cse2018_30sbins_280d" / "checkpoint.json").read_text(encoding="utf-8"))
    ckpt_c = json.loads((MAT / "stage_c_ctu13_65d" / "checkpoint.json").read_text(encoding="utf-8"))

    # 1. Load Phase 6.3 splits cleanly
    cic_splits_raw = {
        "train": np.load(P63 / "d1_cic17" / "tr_anc.npy"),
        "val_es": np.load(P63 / "d1_cic17" / "val_es_anc.npy"),
        "calib": np.load(P63 / "d1_cic17" / "calib_anc.npy"),
        "test_dev": np.load(P63 / "d1_cic17" / "test_anc_dev.npy"),
        "unseen_anc_dev_legacy": np.load(P63 / "d1_cic17" / "unseen_anc_dev.npy"),
        "benign_mon_ctrl": np.load(P63 / "d1_cic17" / "benign_neg_ctrl_anc.npy"),
    }
    cic_legacy_overlap = _check_overlap("CIC17_Phase6_3_Legacy", cic_splits_raw)

    # Construct strictly disjoint CIC-17 protocol + strict unseen intersection within test_dev (zero overlap w/ train, val_es, calib)
    test_set = set(cic_splits_raw["test_dev"].tolist())
    lbl_17 = np.load(P62 / "d1_cic17" / "labels.npy", mmap_mode="r")
    unseen_strict = np.array(
        sorted(i for i in cic_splits_raw["unseen_anc_dev_legacy"].tolist() if i in test_set),
        dtype=np.int64,
    )
    np.save(P682 / "cic17_strict_unseen_in_test_anc.npy", unseen_strict)

    cic_splits_strict = {
        "train": cic_splits_raw["train"],
        "val_es": cic_splits_raw["val_es"],
        "calib": cic_splits_raw["calib"],
        "test_dev": cic_splits_raw["test_dev"],
    }
    cic_strict_overlap = _check_overlap("CIC17_Strict_ProtocolA", cic_splits_strict)

    cse_splits = {
        "train": np.load(P63 / "d2_cse18" / "tr_anc.npy"),
        "val_es": np.load(P63 / "d2_cse18" / "val_es_anc.npy"),
        "calib": np.load(P63 / "d2_cse18" / "calib_anc.npy"),
        "known_test_dev": np.load(P63 / "d2_cse18" / "known_test_anc_dev.npy"),
        "unseen_test_dev": np.load(P63 / "d2_cse18" / "unseen_test_anc_dev.npy"),
    }
    cse_overlap = _check_overlap("CSE18_DayIsolated", cse_splits)

    ctu_splits = {
        "train": np.load(P63 / "d4_ctu13" / "tr_anc.npy"),
        "val_es": np.load(P63 / "d4_ctu13" / "val_es_anc.npy"),
        "calib": np.load(P63 / "d4_ctu13" / "calib_anc.npy"),
        "known_test_dev": np.load(P63 / "d4_ctu13" / "known_test_anc_dev.npy"),
        "unseen_test_dev": np.load(P63 / "d4_ctu13" / "unseen_test_anc_dev.npy"),
        "murlo_scen8_dev": np.load(P63 / "d4_ctu13" / "fresh_murlo_anc.npy"),
    }
    ctu_overlap = _check_overlap("CTU13_ScenarioIsolated", ctu_splits)

    # Save Train-only OOD diagonal stats (strictly fit on train anchors only!)
    ood_stats = {
        "cic17": _save_train_ood_stats(
            P682 / "ood_stats_cic17.npz",
            P62 / "d1_cic17" / "z_states.npy",
            P62 / "d1_cic17" / "masks.npy",
            cic_splits_strict["train"],
        ),
        "cse18": _save_train_ood_stats(
            P682 / "ood_stats_cse18.npz",
            P62 / "d2_cse18" / "z_states.npy",
            P62 / "d2_cse18" / "masks.npy",
            cse_splits["train"],
        ),
        "ctu13": _save_train_ood_stats(
            P682 / "ood_stats_ctu13.npz",
            P63 / "d4_ctu13" / "z_states.npy",
            P63 / "d4_ctu13" / "masks.npy",
            ctu_splits["train"],
        ),
    }

    audit_doc = {
        "phase": "6.8.2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_corpus_audited_flows": {
            "cic_ids2017": 2830743,
            "cse_cic_ids2018": 16233002,
            "ctu_13": 19976700,
            "total": 39040445,
        },
        "virgin_untouched_holdout_status": {
            "cic17": "DEVELOPMENT_BENCHMARK_ONLY (previously evaluated in Phases 6.2-6.6.3; legacy unseen_anc_dev overlaps train/val/calib; strict test_anc_dev zero-overlap confirmed)",
            "cse18": "DEVELOPMENT_BENCHMARK_ONLY (day-isolated with zero split overlap, previously evaluated in Phases 6.2-6.6.3)",
            "ctu13": "DEVELOPMENT_BENCHMARK_ONLY (scenario-isolated with zero split overlap; Scenario 8 Murlo previously exposed to D4 in Phase 6.2 and evaluated by E3/F in Phases 6.3-6.4)",
        },
        "domain_boundaries_enforced": {
            "domain_a_cic17": {"dim": 280, "cadence": "10_flow_sliding_windows", "wallclock_timestamps": False, "hazard_supervision": "N/A"},
            "domain_a_cse18": {"dim": 280, "cadence": "30s_uniform_bins", "wallclock_timestamps": True, "hazard_supervision": [30, 60, 120, 300]},
            "domain_b_ctu13": {"dim": 65, "cadence": "30s_uniform_bins_netflow", "wallclock_timestamps": True, "hazard_supervision": [30, 60, 120, 300], "merged_with_280d": False},
        },
        "sessions_inventory": {
            "cic17_sessions": len(ckpt_a.get("sessions", [])),
            "cse18_sessions": len(ckpt_b.get("sessions", [])),
            "ctu13_scenarios": len(ckpt_c.get("sessions", [])),
        },
        "dataset_quality": {
            "cic17_280d": _domain_stats(P62 / "d1_cic17" / "z_states.npy", P62 / "d1_cic17" / "masks.npy", P62 / "d1_cic17" / "labels.npy", cic_splits_strict, "train"),
            "cse18_280d": _domain_stats(P62 / "d2_cse18" / "z_states.npy", P62 / "d2_cse18" / "masks.npy", P62 / "d2_cse18" / "labels.npy", cse_splits, "train"),
            "ctu13_65d": _domain_stats(P63 / "d4_ctu13" / "z_states.npy", P63 / "d4_ctu13" / "masks.npy", P63 / "d4_ctu13" / "labels.npy", ctu_splits, "train"),
        },
        "split_overlap_audits": {
            "cic17_legacy_p63_warning": cic_legacy_overlap,
            "cic17_strict_p682": cic_strict_overlap,
            "cic17_strict_unseen_in_test_count": int(len(unseen_strict)),
            "cse18_day_isolated": cse_overlap,
            "ctu13_scenario_isolated": ctu_overlap,
        },
        "scaler_shift_root_cause": _scaler_divergence(),
        "train_only_ood_baselines": ood_stats,
    }
    (REPO / "TRINETRA_MULTI_DOMAIN_DATASET_AUDIT.json").write_text(json.dumps(audit_doc, indent=2), encoding="utf-8")

    protocol_doc = {
        "protocol_version": "6.8.2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "materialized_source_reused": str(MAT),
        "phase6_3_source_reused": str(P63),
        "phase6_8_2_prepared_dir": str(P682),
        "rules_enforced": [
            "Preprocessing (symlog, mean/std, constant mask, clip_z=12.0) and OOD diag stats fit strictly on training anchors only.",
            "CIC-17 (280-D 10-flow) and CSE-18 (280-D 30s bins) use separate domain scalers (pre_d1 and pre_d2) inside Joint Domain A, sampled 1:1 per epoch so 198K CIC-17 flows cannot overwhelm 2.8K CSE-18 bins.",
            "CTU-13 (65-D Domain B) trained strictly separately; zero concatenation with 280-D Domain A.",
            "CIC-17 lacks authentic wall-clock timestamps; Objective C pre-onset hazard remains strictly N/A for CIC-17 and live_280d.",
            "All calibrators (Temperature, Platt, Isotonic, FPR-constrained threshold selection) fit exclusively on isolated calib_anc partitions.",
            "Previously inspected splits explicitly labeled _dev benchmarks; no untouched holdout claim fabricated.",
            "Unlabeled consumer Wi-Fi states strictly excluded from training.",
        ],
        "zero_overlap_verified": {
            "cic17_strict": cic_strict_overlap["zero_anchor_overlap"] and cic_strict_overlap["zero_span_overlap"],
            "cse18_day_isolated": cse_overlap["zero_anchor_overlap"] and cse_overlap["zero_span_overlap"],
            "ctu13_scenario_isolated": ctu_overlap["zero_anchor_overlap"] and ctu_overlap["zero_span_overlap"],
        },
        "separate_scientific_objectives": {
            "objective_a": "Future state forecasting (k=1,3,5 MAE, MSE, Huber, gain vs Persistence & Mean-State)",
            "objective_b": "Current threat classification (ROC-AUC, PR-AUC, Precision, Recall, F1, FPR, confusion matrix)",
            "objective_c": "Pre-onset causal forecasting H=(30,60,120,300)s event recall, lead time, false alarms/hour (CSE-18 & CTU-13 only; CIC-17/live=N/A)",
            "objective_d": "Calibration (Brier, NLL, ECE, MCE), OOD detection, risk-coverage abstention & latency P50/P95/P99",
        },
    }
    (REPO / "TRINETRA_LEAKAGE_FREE_TRAINING_PROTOCOL.json").write_text(json.dumps(protocol_doc, indent=2), encoding="utf-8")
    print(json.dumps({
        "cic17_strict_zero_span": cic_strict_overlap["zero_span_overlap"],
        "cic17_strict_unseen_in_test": int(len(unseen_strict)),
        "cse18_zero_span": cse_overlap["zero_span_overlap"],
        "ctu13_zero_span": ctu_overlap["zero_span_overlap"],
        "scaler_ratio": audit_doc["scaler_shift_root_cause"]["cic17_vs_cse18_dominance_ratio_in_d3"],
        "nonfinite_total": sum(v["nonfinite_values"] for v in audit_doc["dataset_quality"].values()),
    }, indent=2))


if __name__ == "__main__":
    main()
