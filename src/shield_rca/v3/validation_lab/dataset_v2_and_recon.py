"""Phase 9.18.2 Reconciliation, 40-Figure Matrix & Defensive Intervention Dataset V2 Builder."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from .config import DATASET_ROOT, P9181_ROOT, P9182_RESEARCH_ROOT, P919_DATASETS_DIR


def build_rv_reconciliation() -> dict[str, Any]:
    """Reconcile RV01-RV60 individually (never alters original Phase 9.18.1 outputs)."""
    rp = P9181_ROOT / "evaluation" / "rv01_rv60_results.json"
    if not rp.exists():
        return {"status": "MISSING_SOURCE"}
    raw = json.loads(rp.read_text(encoding="utf-8"))
    special_notes = {
        "RV09": ("Official full CycloneDX/SPDX schemas cached", "Offline env without cached official schemas; Draft-2020-12 contract validated", "Cache official CycloneDX 1.5 / SPDX 2.3 JSON schemas locally"),
        "RV13": ("New untouched real-world holdout available", "0 new untouched real datasets; all CIC17/CSE18 splits previously examined", "Supply a genuinely new labelled capture not seen during dev"),
        "RV22": ("20% stretch target met on Wed K=10 Ridge", "Actual +16.80% < 20% target (PARTIAL_IMPROVEMENT); threshold unchanged", "Run resource-gated GPU neural improvements once C:>=15GB"),
        "RV25": ("Fresh GPU neural retraining", "C: free < 15 GB & RAM < 4 GB gate blocks full GPU training", "Free >=5 GB on C: and close heavy apps before explicit auth"),
        "RV45": ("GPU VRAM training benchmark", "Same C:/RAM hardware gate blocks new GPU training", "Run under authorized GPU window after gates pass"),
        "RV49": ("Action-conditioned eligibility honest", "0 real-world operational interventions in 08/09 datasets", "Collect authorized real/isolated-guest intervention outcomes"),
    }
    outstanding = []
    for r in raw.get("scenarios", []):
        if r["id"] in special_notes:
            req, reason, nxt = special_notes[r["id"]]
            outstanding.append({
                "id": r["id"], "status": r["status"], "original_requirement": req,
                "actual": r["actual"], "reason": reason, "next_step": nxt,
            })
    return {
        "original_counts": raw.get("counts", {}),
        "total": raw.get("total", 0),
        "outstanding_reconciled": outstanding,
        "conformal_sample_semantics": {
            "reported_n_cal": 835240,
            "forecast_windows": 2983,
            "scalar_feature_dims": 280,
            "verification": "2983 * 280 = 835240 scalar targets (NOT 835240 independent time windows!)",
        },
    }


def build_40_figure_matrix() -> list[dict[str, Any]]:
    """Honest 40-row matrix reconciling 15 generated + 25 unavailable/not-generated figures."""
    cp = P9181_ROOT / "figures" / "figures_catalog.json"
    gen = {}
    if cp.exists():
        for f in json.loads(cp.read_text(encoding="utf-8")):
            if f.get("status") == "GENERATED":
                gen[f["id"]] = f
    rows_spec = [
        ("F01", "Dataset distribution", "fig01_model_inventory", "Available inventory bar chart"),
        ("F02", "Class distribution", None, "Class-level raw arrays not cached in JSON summary"),
        ("F03", "Temporal partition visualization", None, "Per-window timestamp arrays not stored in compact manifest"),
        ("F04", "Feature availability and variance", None, "Per-feature variance vector not persisted in summary JSON"),
        ("F05", "Model architecture comparison", "fig04_neural_multiseed_k1", "Generated"),
        ("F06", "Training and validation loss", "fig15_training_curve_n1", "Generated"),
        ("F07", "Forecast MAE by horizon", "fig02_forecast_mae_by_horizon", "Generated"),
        ("F08", "Forecast RMSE by horizon", None, "Covered in CSV table; dedicated RMSE chart omitted"),
        ("F09", "MASE comparison", None, "Covered in CSV table; dedicated MASE chart omitted"),
        ("F10", "Persistence-relative improvement", "fig03_persistence_skill", "Generated"),
        ("F11", "Ridge-relative improvement", None, "No model beats Ridge consistently across all horizons"),
        ("F12", "Model performance by seed", "fig04_neural_multiseed_k1", "Error bars show 3-seed std"),
        ("F13", "Forecast confidence intervals", None, "Block bootstrap per-horizon array not plotted separately"),
        ("F14", "Actual vs predicted trajectories", None, "Raw step-by-step prediction arrays not persisted"),
        ("F15", "Forecast residual distribution", None, "Raw residual vectors not persisted in manifest"),
        ("F16", "Cross-dataset generalization", "fig07_cross_dataset_gen", "Generated"),
        ("F17", "Distribution drift", "fig08_distribution_shift_psi", "Generated"),
        ("F18", "Early-warning ROC curves", None, "Threshold curve points not stored (AUC summary only)"),
        ("F19", "Precision-recall curves", None, "Threshold curve points not stored (PR-AUC summary only)"),
        ("F20", "Warning lead-time distribution", None, "Only 2 pre-onset DDoS episodes (insufficient for hist)"),
        ("F21", "Episode-level detection comparison", None, "Only 2 eligible episodes in Fri-DDoS"),
        ("F22", "Reliability diagram", "fig09_reliability_fri_ddos", "Generated"),
        ("F23", "Calibration before and after", "fig10_calibration_synthetic", "Generated (SYNTHETIC)"),
        ("F24", "Prediction interval coverage", "fig11_conformal_coverage", "Generated"),
        ("F25", "Ablation study comparison", "fig06_tcn_loss_ablation", "Generated"),
        ("F26", "Missing-data robustness", None, "Controlled sweep not yet persisted to plotting CSV"),
        ("F27", "Model inference latency", None, "CPU latency measured; separate multi-model chart omitted"),
        ("F28", "Model memory usage", None, "Peak RSS measured; per-model isolation chart omitted"),
        ("F29", "Model parameter comparison", "fig05_params_vs_duration", "Generated"),
        ("F30", "Training duration", "fig05_params_vs_duration", "Combined scatter"),
        ("F31", "Incremental learning performance", "fig12_incremental_forgetting", "Generated (SYNTHETIC)"),
        ("F32", "Forgetting assessment", "fig12_incremental_forgetting", "Generated (SYNTHETIC)"),
        ("F33", "Federated simulation convergence", "fig13_federated_sim", "Generated (SIMULATED)"),
        ("F34", "Intervention evidence composition", "fig14_intervention_audit", "Generated"),
        ("F35", "Verified fixture recovery comparison", None, "Measured in Phase 9.19 LAB benchmarks JSON/CSV"),
        ("F36", "Rollback reliability", None, "Measured in Phase 9.19 LAB benchmarks"),
        ("F37", "Governance decision outcomes", None, "Summarized in ML/RV/LAB tables"),
        ("F38", "Digital twin simulation comparison", None, "Summarized in DT/LAB tables"),
        ("F39", "End-to-end workflow timing", None, "Measured in e2e_demo_trace.json"),
        ("F40", "Overall research limitations matrix", None, "Tabulated in 03_FINAL_CLASSIFICATIONS.md"),
    ]
    out = []
    for fid, req, mapped, note in rows_spec:
        if mapped and mapped in gen:
            status = "GENERATED"
            base = str(P9181_ROOT / "figures" / mapped)
            out.append({"figure_id": fid, "requirement": req, "status": status, "source_fig": mapped, "svg": f"{base}.svg", "pdf": f"{base}.pdf", "png": f"{base}.png", "csv": f"{base}.csv", "reason": note})
        else:
            out.append({"figure_id": fid, "requirement": req, "status": "NOT_GENERATED", "source_fig": None, "svg": "", "pdf": "", "png": "", "csv": "", "reason": note})
    return out


def build_intervention_dataset_v2() -> dict[str, Any]:
    """Deduplicate 08/09 deterministically, quarantine payload conflicts, write Parquet V2 (read-only on originals!)."""
    P919_DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    ds = DATASET_ROOT

    def process_sub(sub: str, id_key: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int, int]:
        root = ds / sub
        seen_lines: set[str] = set()
        exact_dups = 0
        by_id: dict[str, dict[str, Any]] = {}
        conflicts: list[dict[str, Any]] = []
        clean_rows: list[dict[str, Any]] = []
        for f in sorted(root.rglob("*.jsonl")):
            for ln in f.open("r", encoding="utf-8", errors="replace"):
                ln = ln.strip()
                if not ln:
                    continue
                lh = hashlib.sha256(ln.encode("utf-8")).hexdigest()
                if lh in seen_lines:
                    exact_dups += 1
                    continue
                seen_lines.add(lh)
                obj = json.loads(ln)
                rid = str(obj.get(id_key, ""))
                rec = {
                    id_key: rid,
                    "episode_id": str(obj.get("episode_id", "")),
                    "evidence_class": str(obj.get("evidence_class", "UNKNOWN")),
                    "source_file": str(f.relative_to(root)),
                    "payload_sha256": lh,
                    "selected_action": str(obj.get("selected_action", "")),
                    "recovery_status": str(obj.get("recovery_status", "")),
                    "environment_class": "CONTROLLED_FIXTURE" if "CONTROLLED" in str(obj.get("evidence_class", "")) else "SYNTHETIC_SIMULATED",
                    "operational_record": False,
                }
                if rid and rid in by_id:
                    conflicts.append({"conflict_id": rid, "reason": "shared_id_different_payload", "src_a": by_id[rid]["source_file"], "src_b": rec["source_file"]})
                else:
                    if rid:
                        by_id[rid] = rec
                    clean_rows.append(rec)
        return clean_rows, conflicts, exact_dups, len(seen_lines)

    iv_rows, iv_conf, iv_dups, iv_unique_lines = process_sub("08_defensive_intervention", "intervention_id")
    oc_rows, oc_conf, oc_dups, oc_unique_lines = process_sub("09_recovery_outcome", "intervention_id")

    oc_map = {r["intervention_id"]: r for r in oc_rows}
    links = []
    for r in iv_rows:
        iid = r["intervention_id"]
        o = oc_map.get(iid)
        links.append({
            "intervention_id": iid,
            "linked": o is not None,
            "evidence_class": r["evidence_class"],
            "outcome_status": o["recovery_status"] if o else "MISSING",
            "quarantined_conflict": any(c["conflict_id"] == iid for c in iv_conf + oc_conf),
        })

    pq.write_table(pa.Table.from_pylist(iv_rows), str(P919_DATASETS_DIR / "defensive_intervention_v2.parquet"))
    pq.write_table(pa.Table.from_pylist(oc_rows), str(P919_DATASETS_DIR / "recovery_outcome_v2.parquet"))
    pq.write_table(pa.Table.from_pylist(links), str(P919_DATASETS_DIR / "intervention_outcome_links_v2.parquet"))

    quality = {
        "schema_version": "intervention-dataset-v2",
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "08_defensive_intervention": {
            "unique_lines": iv_unique_lines, "exact_duplicate_lines": iv_dups,
            "clean_unique_id_rows": len(iv_rows), "quarantined_shared_id_conflicts": len(iv_conf),
            "operational_records": 0,
        },
        "09_recovery_outcome": {
            "unique_lines": oc_unique_lines, "exact_duplicate_lines": oc_dups,
            "clean_unique_id_rows": len(oc_rows), "quarantined_shared_id_conflicts": len(oc_conf),
            "operational_records": 0,
        },
        "linked_pairs": sum(1 for l in links if l["linked"]),
        "missing_outcomes": sum(1 for l in links if not l["linked"]),
        "action_conditioned_status": "INSUFFICIENT_INTERVENTION_EVIDENCE",
        "auto_trained_on_v2": False,
        "originals_modified": False,
    }
    (P919_DATASETS_DIR / "evidence_quality_v2.json").write_text(json.dumps(quality, indent=2), encoding="utf-8")
    (P919_DATASETS_DIR / "dataset_manifest_v2.json").write_text(json.dumps({
        **quality,
        "outputs": [
            "defensive_intervention_v2.parquet",
            "recovery_outcome_v2.parquet",
            "intervention_outcome_links_v2.parquet",
            "evidence_quality_v2.json",
        ],
    }, indent=2), encoding="utf-8")
    return quality
