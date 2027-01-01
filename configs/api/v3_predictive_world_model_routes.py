"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.9B/9.9C Predictive World Model Research.

Namespace: /api/v3/predictive-world-model
- Read-only research API; zero neural training, zero model promotion, zero arbitrary paths/SQL.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse

from api.security import verify_sensitive_operator_token
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats
from shield_rca.v3.predictive_world_model.service import PredictiveWorldModelService

v3_pwm_router = APIRouter(
    prefix="/api/v3/predictive-world-model",
    tags=["V3 Predictive World Model Research"],
)


def _svc() -> PredictiveWorldModelService:
    ov = os.getenv("TRINETRA_PWM_V3_ROOT", "").strip()
    return PredictiveWorldModelService(research_root=Path(ov) if ov else None)


@v3_pwm_router.get("/overview")
async def pwm_overview():
    return _svc().get_overview()


@v3_pwm_router.get("/datasets")
async def pwm_datasets():
    return {"items": _svc().get_datasets()}


@v3_pwm_router.get("/feature-contract")
async def pwm_feature_contract(limit: int = Query(default=280, ge=1, le=280)):
    return {"items": _svc().get_feature_contract()[:limit]}


@v3_pwm_router.get("/feature-quality")
async def pwm_feature_quality():
    q = _svc().get_feature_quality()
    return {"items": [{"dataset_id": k, **v} for k, v in q.items()]}


@v3_pwm_router.get("/splits")
async def pwm_splits():
    return _svc().get_splits()


@v3_pwm_router.get("/leakage")
async def pwm_leakage():
    return _svc().get_leakage()


@v3_pwm_router.get("/horizon-metrics")
async def pwm_horizon_metrics(horizon: int | None = Query(default=None)):
    items = _svc().get_horizon_metrics()
    if horizon is not None:
        items = [x for x in items if x.get("horizon") == horizon]
    return {"items": items}


@v3_pwm_router.get("/feature-errors")
async def pwm_feature_errors():
    return {"items": _svc().get_feature_errors()}


@v3_pwm_router.get("/external-generalization")
async def pwm_external_gen():
    return _svc().get_external_gen()


@v3_pwm_router.get("/neural-readiness")
async def pwm_neural_readiness():
    return {"items": _svc().get_neural_readiness()}


@v3_pwm_router.get("/phase9-9d/summary")
async def pwm_99d_summary():
    import json
    from shield_rca.v3.core.portable_paths import get_default_research_root; p = get_default_research_root("phase9_9/phase9_9D/manifests/phase9_9d_results.json")
    if not p.exists():
        return {"status": "NOT_RUN", "gpu_used": False, "runs": []}
    d = json.loads(p.read_text(encoding="utf-8"))
    return {
        "phase": "9.9D",
        "hardware": d.get("hardware"),
        "gpu_used": d.get("gpu_used", False),
        "strongest_by_horizon": d.get("strongest_by_horizon"),
        "multi_seed_summary": d.get("multi_seed_summary"),
        "tcn_loss_ablation": d.get("tcn_loss_ablation"),
        "causality_checks": d.get("causality_checks"),
        "reload_checks_seed42": d.get("reload_checks_seed42"),
        "feature_group_attribution_gru_k1": d.get("feature_group_attribution_gru_k1"),
        "runs_count": len(d.get("neural_runs", [])),
    }


@v3_pwm_router.get("/phase9-9d/runs")
async def pwm_99d_runs():
    import json
    from shield_rca.v3.core.portable_paths import get_default_research_root; p = get_default_research_root("phase9_9/phase9_9D/manifests/phase9_9d_results.json")
    if not p.exists():
        return {"items": []}
    d = json.loads(p.read_text(encoding="utf-8"))
    items = [
        {
            "experiment_id": r["experiment_id"], "arch": r["arch"], "seed": r["seed"],
            "device_used": r["device_used"], "status": r["status"], "epochs_completed": r["epochs_completed"],
            "best_val_loss": r["best_val_loss"], "param_delta_l2": r["param_delta_l2"],
            "k1_mae": r["horizon_metrics"][0]["mae"], "k10_mae": r["horizon_metrics"][3]["mae"],
            "k1_imp_pct": r["horizon_metrics"][0]["improvement_vs_persistence_mae_pct"],
            "checkpoint_sha256": r["checkpoint_sha256"][:12],
        }
        for r in d.get("neural_runs", [])
    ]
    return {"items": items}


@v3_pwm_router.get("/export-formats")
async def pwm_export_formats():
    return get_supported_formats()


def _load_99e_manifest() -> dict:
    ov = os.getenv("TRINETRA_PWM_99E_MANIFEST", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_research_root; p = Path(ov) if ov else get_default_research_root("phase9_9/phase9_9E/manifests/phase9_9e_results.json")
    if not p.exists():
        return {"status": "NOT_RUN", "phase": "9.9E"}
    return json.loads(p.read_text(encoding="utf-8"))


@v3_pwm_router.get("/phase9-9e/summary")
async def pwm_99e_summary():
    d = _load_99e_manifest()
    if d.get("status") == "NOT_RUN":
        return d
    return {
        "phase": d.get("phase", "9.9E"),
        "status": "COMPLETED_WITH_SCIENTIFIC_LIMITATIONS",
        "untouched_holdouts": d.get("untouched_holdouts", []),
        "previously_evaluated": d.get("previously_evaluated", []),
        "val_ensemble_weights": d.get("val_ensemble_weights", {}),
        "ensemble_results": d.get("ensemble_results", []),
        "early_warning_count": len(d.get("early_warning_results", [])),
        "calibration_fri_ddos_k10": d.get("calibration_fri_ddos_k10", {}),
        "robustness": d.get("robustness", {}),
        "db_integrity": d.get("db_integrity", "unknown"),
        "db_counts": d.get("db_counts", {}),
        "parquet_rows": d.get("parquet_rows", 0),
        "parquet_bytes": d.get("parquet_bytes", 0),
        "latency_benchmarks": d.get("latency_benchmarks", []),
        "total_duration_ms": d.get("total_duration_ms", 0.0),
        "peak_rss_mb": d.get("peak_rss_mb", 0.0),
        "safety_flags": {
            "SAFE_MODE": True,
            "guardian_required": True,
            "remediation_authorized": False,
            "host_execution_enabled": False,
            "account_mutation_enabled": False,
            "auto_retrain_enabled": False,
            "production_promotion_enabled": False,
        },
    }


@v3_pwm_router.get("/phase9-9e/early-warnings")
async def pwm_99e_early_warnings(dataset_id: str | None = Query(default=None)):
    d = _load_99e_manifest()
    items = d.get("early_warning_results", [])
    if dataset_id:
        items = [x for x in items if x.get("dataset_id") == dataset_id]
    return {
        "phase": "9.9E",
        "lead_unit": "window_step",
        "evidence_class": "PREDICTED",
        "remediation_authorized": False,
        "items": items,
    }


@v3_pwm_router.get("/phase9-9e/uncertainty")
async def pwm_99e_uncertainty():
    d = _load_99e_manifest()
    return {
        "phase": "9.9E",
        "prediction_intervals_fri_ddos_k1": d.get("prediction_intervals_fri_ddos_k1", {}),
        "calibration_fri_ddos_k10": d.get("calibration_fri_ddos_k10", {}),
        "block_bootstrap_ci_fri_ddos_k1": d.get("block_bootstrap_ci_fri_ddos_k1", {}),
        "distribution_shift_psi": d.get("distribution_shift_psi", {}),
        "robustness": d.get("robustness", {}),
    }


@v3_pwm_router.get("/phase9-9e/attribution")
async def pwm_99e_attribution():
    d = _load_99e_manifest()
    return {
        "phase": "9.9E",
        "state_delta_attribution_sample": d.get("state_delta_attribution_sample", {}),
        "attribution_seed_stability_lstm": d.get("attribution_seed_stability_lstm", {}),
        "causality_claimed": False,
        "mitre_mapping_status": "UNMAPPED_STATISTICAL_STATE_ONLY",
    }


@v3_pwm_router.get("/phase9-9e/digital-twin")
async def pwm_99e_digital_twin():
    d = _load_99e_manifest()
    return {
        "phase": "9.9E",
        "digital_twin_snapshot": d.get("digital_twin_snapshot", {}),
        "incident_bridge_hard_negatives": d.get("incident_bridge_hard_negatives", {}),
        "predicted_promoted_to_observed": False,
    }


@v3_pwm_router.get("/phase9-9e/advisories")
async def pwm_99e_advisories():
    d = _load_99e_manifest()
    adv = d.get("cyberheal_advisory_sample")
    return {
        "phase": "9.9E",
        "items": [adv] if adv else [],
        "guardian_required": True,
        "remediation_authorized": False,
        "host_execution_enabled": False,
    }


_ALLOWED_99E_EXPORT_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


@v3_pwm_router.get("/phase9-9e/export/{fmt}")
async def pwm_99e_export(fmt: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    if f not in _ALLOWED_99E_EXPORT_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    d = _load_99e_manifest()
    rows = []
    for item in d.get("early_warning_results", []):
        sm = item.get("step_metrics", {})
        em = item.get("episode_metrics", {})
        rows.append({
            "dataset_id": item.get("dataset_id", ""),
            "model_id": item.get("model_id", ""),
            "horizon_steps": item.get("forecast_horizon_steps", 0),
            "roc_auc": sm.get("roc_auc", ""),
            "pr_auc": sm.get("pr_auc", ""),
            "precision": sm.get("precision", ""),
            "recall": sm.get("recall", ""),
            "f1": sm.get("f1", ""),
            "episodes_total": em.get("total_episodes", 0),
            "episodes_early": em.get("early_warnings_matched", 0),
            "episodes_late": em.get("onset_or_late_detections", 0),
            "episodes_missed": em.get("missed_events", 0),
            "median_lead_steps": em.get("median_lead_steps", ""),
            "lead_unit": em.get("lead_unit", "window_step"),
            "evidence_class": "PREDICTED",
            "remediation_authorized": False,
        })
    exp_ov = os.getenv("TRINETRA_PWM_99E_EXPORT_DIR", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_export_root; export_root = Path(exp_ov) if exp_ov else get_default_export_root("phase9_9/phase9_9E")
    export_root.mkdir(parents=True, exist_ok=True)
    out_path = export_root / f"phase9_9e_early_warnings.{f}"
    res = export_rows(
        rows,
        fmt=f,
        out_path=out_path,
        allowed_roots=[export_root],
        redact=True,
        title="TRINETRA Phase 9.9E Early Warning Results",
        source_id="predictive_world_model_99e",
        dataset_version="v3.0-9.9E",
    )
    if res.get("status") == "DEPENDENCY_MISSING":
        raise HTTPException(status_code=501, detail=res)
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)


@v3_pwm_router.post("/training/lock")
async def pwm_training_lock(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(status_code=409, detail={"status": "PHASE_9_9E_READ_ONLY_GPU_BLOCKED", "gpu_training_activated": False})
