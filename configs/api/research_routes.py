"""Read-Only Experimental Predictive Validation Research API Router for TRINETRA Phase 4.3.

Exposes strictly read-only `/api/v1/research/*` endpoints backed by persisted Phase 4.3
empirical artifacts under `artifacts/final_project_completion/phase4_3/`.

Non-Negotiable Safety & Scientific Honesty Guarantees:
- Read-only research artifacts ONLY; zero CyberHeal execution authority.
- Candidate C remains UNPROMOTED; active production checkpoint unchanged.
- Never leaks test labels or future targets into live inference endpoints.
- Preserves null (`None`) for undefined single-class metrics instead of fabricating zeros.
"""

from __future__ import annotations

import csv
import json
import logging
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/research", tags=["Phase 4.3 Predictive Validation Research"])

PHASE43_DIR = Path("artifacts/final_project_completion/phase4_3")
_CACHE: dict[str, tuple[float, Any]] = {}


def _cached(key: str, builder, ttl_sec: float = 15.0) -> Any:
    now = time.time()
    hit = _CACHE.get(key)
    if hit and (now - hit[0]) < ttl_sec:
        return hit[1]
    val = builder()
    _CACHE[key] = (now, val)
    return val


def _read_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("Research JSON read failed for %s: %s", path, exc)
        return None


def _coerce_csv_value(val: str | None) -> Any:
    if val is None or val == "":
        return None
    if val in ("True", "true"):
        return True
    if val in ("False", "false"):
        return False
    try:
        if "." in val or "e-" in val.lower() or "e+" in val.lower():
            return float(val)
        return int(val)
    except ValueError:
        return val


def _read_csv(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        with open(path, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            return [{k: _coerce_csv_value(v) for k, v in row.items()} for row in reader]
    except Exception as exc:
        logger.warning("Research CSV read failed for %s: %s", path, exc)
        return []


def _load_bundle() -> dict[str, Any]:
    return {
        "governance_banner": {
            "status_badge": "EXPERIMENTAL / RESEARCH ONLY (ZERO LIVE ACTION AUTHORITY)",
            "active_production_checkpoint": "artifacts/world_model/best_model.pt",
            "candidate_c_status": "SHADOW EVALUATION / UNPROMOTED",
            "safe_mode": True,
        },
        "protocol": _read_json(PHASE43_DIR / "FROZEN_RESEARCH_PROTOCOL.json"),
        "split_manifest": _read_json(PHASE43_DIR / "DATASET_SPLIT_MANIFEST.json"),
        "checkpoint_integrity": _read_json(PHASE43_DIR / "CHECKPOINT_INTEGRITY_REPORT.json"),
        "dataset_inventory": _read_csv(PHASE43_DIR / "DATASET_INVENTORY.csv"),
        "dataset_eligibility": _read_csv(PHASE43_DIR / "DATASET_FORECASTING_ELIGIBILITY.csv"),
        "world_model_forecast_benchmark": _read_csv(PHASE43_DIR / "WORLD_MODEL_FORECAST_BENCHMARK.csv"),
        "multi_horizon_forecast_results": _read_csv(PHASE43_DIR / "MULTI_HORIZON_FORECAST_RESULTS.csv"),
        "future_event_prediction": _read_csv(PHASE43_DIR / "FUTURE_EVENT_PREDICTION_RESULTS.csv"),
        "pre_onset_warnings": _read_csv(PHASE43_DIR / "PRE_ONSET_WARNING_RESULTS.csv"),
        "false_warning_analysis": _read_csv(PHASE43_DIR / "FALSE_WARNING_ANALYSIS.csv"),
        "forecast_ablation": _read_csv(PHASE43_DIR / "FORECAST_CONTRIBUTION_ABLATION.csv"),
        "signal_ablation": _read_csv(PHASE43_DIR / "SIGNAL_ABLATION_RESULTS.csv"),
        "attack_categories": _read_csv(PHASE43_DIR / "ATTACK_CATEGORY_EVALUATION.csv"),
        "negative_controls": _read_csv(PHASE43_DIR / "NEGATIVE_CONTROL_RESULTS.csv"),
        "evidence_manifest": _read_json(PHASE43_DIR / "FORECAST_WARNING_EVIDENCE_MANIFEST.json"),
        "claims_registry": _read_csv(PHASE43_DIR / "SCIENTIFIC_CLAIMS_REGISTRY.csv"),
        "sih_matrix": _read_csv(PHASE43_DIR / "SIH26153_REQUIREMENTS_TRACEABILITY_MATRIX.csv"),
    }


@router.get("/predictive-validation", summary="Complete Phase 4.3 pre-onset forecasting & scientific validation summary")
def get_predictive_validation_summary():
    return _cached("p43_bundle", _load_bundle)


@router.get("/events", summary="Filterable causal attack event and onset registry")
def get_attack_events(
    dataset: str | None = Query(default=None),
    split: str | None = Query(default=None),
    stage: str | None = Query(default=None),
    limit: int = Query(default=500, ge=1, le=2000),
):
    rows = _cached("p43_events", lambda: _read_csv(PHASE43_DIR / "ATTACK_EVENT_REGISTRY.csv"))
    if dataset:
        rows = [r for r in rows if str(r.get("dataset", "")).lower() == dataset.lower()]
    if split:
        rows = [r for r in rows if str(r.get("split_name", "")).lower() == split.lower()]
    if stage:
        rows = [r for r in rows if str(r.get("attack_stage", "")).lower() == stage.lower()]
    return {"total_matching": len(rows), "events": rows[:limit]}


@router.get("/baselines", summary="Matched pre-onset predictions across Baselines A-H and Tree models")
def get_baseline_comparisons(
    benchmark: str | None = Query(default=None),
    horizon: str | None = Query(default=None),
):
    rows = _cached("p43_fut", lambda: _read_csv(PHASE43_DIR / "FUTURE_EVENT_PREDICTION_RESULTS.csv"))
    if benchmark:
        rows = [r for r in rows if str(r.get("benchmark", "")).lower() == benchmark.lower()]
    if horizon:
        rows = [r for r in rows if str(r.get("horizon", "")).lower() == horizon.lower()]
    return {"total": len(rows), "results": rows}


@router.get("/warnings", summary="Pre-onset warning lead times, false warning rates & evidence cards")
def get_pre_onset_warnings(benchmark: str | None = Query(default=None)):
    warn = _cached("p43_warn", lambda: _read_csv(PHASE43_DIR / "PRE_ONSET_WARNING_RESULTS.csv"))
    fw = _cached("p43_fw", lambda: _read_csv(PHASE43_DIR / "FALSE_WARNING_ANALYSIS.csv"))
    ev = _cached("p43_cards", lambda: _read_json(PHASE43_DIR / "FORECAST_WARNING_EVIDENCE_MANIFEST.json"))
    if benchmark:
        warn = [r for r in warn if str(r.get("benchmark", "")).lower() == benchmark.lower()]
        fw = [r for r in fw if str(r.get("benchmark", "")).lower() == benchmark.lower()]
    return {
        "status_badge": "EXPERIMENTAL / RESEARCH ONLY",
        "warning_results": warn,
        "false_warnings": fw,
        "evidence_manifest": ev,
    }


@router.get("/ablations", summary="Marginal contribution of World Model forecasts and signal channel ablations")
def get_ablation_studies():
    return {
        "forecast_contribution": _cached("p43_ab_f", lambda: _read_csv(PHASE43_DIR / "FORECAST_CONTRIBUTION_ABLATION.csv")),
        "signal_ablations": _cached("p43_ab_s", lambda: _read_csv(PHASE43_DIR / "SIGNAL_ABLATION_RESULTS.csv")),
        "attack_categories": _cached("p43_cat", lambda: _read_csv(PHASE43_DIR / "ATTACK_CATEGORY_EVALUATION.csv")),
    }


@router.get("/negative-controls", summary="100-iteration empirical permutation & causal controls")
def get_negative_controls():
    return {
        "negative_controls": _cached("p43_nc", lambda: _read_csv(PHASE43_DIR / "NEGATIVE_CONTROL_RESULTS.csv")),
    }


@router.get("/claims", summary="Scientific Claims Registry and SIH26153 traceability matrix")
def get_claims_and_traceability():
    return {
        "claims_registry": _cached("p43_cl", lambda: _read_csv(PHASE43_DIR / "SCIENTIFIC_CLAIMS_REGISTRY.csv")),
        "sih26153_matrix": _cached("p43_sih", lambda: _read_csv(PHASE43_DIR / "SIH26153_REQUIREMENTS_TRACEABILITY_MATRIX.csv")),
    }
