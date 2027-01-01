"""TRINETRA Phase 6.5 Versioned Authenticated Shadow & Operational Intelligence APIs.

Prefix: `/api/v1/shadow`
Guarantees:
- Zero writes or routing into production `PredictiveTriggerGate`, `ExecutorAgent`, or `cyberheal.db`.
- Enforces local operator token authorization on all mutating controls and telemetry exports.
- Bounded requests, explicit schema/domain checks, and zero fabricated metrics.
"""

from __future__ import annotations

import csv
import io
import json
import logging
from pathlib import Path
from typing import Any, Literal

import numpy as np
from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from api.security import verify_sensitive_operator_token
from shield_rca.cyberheal.guardian_engine import is_safe_mode_enforced
from shield_rca.world_model.inference_preprocessor import build_model_preprocessing_compatibility_matrix
from shield_rca.world_model.shadow_intelligence_service import (
    ShadowServiceError,
    shadow_intelligence_service,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/shadow", tags=["Phase 6.5 Shadow Intelligence"])

REPO_ROOT = Path(__file__).resolve().parents[2]


def _require_operator_auth(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated local operator token required (X-TRINETRA-Token or Bearer).",
        )


def _read_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("Failed to read JSON %s: %s", path, exc)
        return None


def _read_csv(path: Path, limit: int = 500) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        with path.open("r", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        return rows[:limit]
    except Exception as exc:
        logger.warning("Failed to read CSV %s: %s", path, exc)
        return []


class ShadowControlRequest(BaseModel):
    reason: str = Field(default="Operator control request", min_length=2, max_length=240)
    actor: str = Field(default="soc_operator", min_length=2, max_length=64)


class ShadowEvaluateRequest(BaseModel):
    domain: Literal["cic17", "cse18", "ctu13", "pcap_280d"]
    state_sequence: list[list[float]] = Field(..., min_length=1, max_length=16)
    replay_session_id: str = Field(default="api_shadow_session", min_length=2, max_length=80)
    source_dataset: str = Field(default="api_replay", min_length=2, max_length=80)
    observation_ts: float | None = None
    has_valid_timestamps: bool | None = None
    model_override_id: str | None = Field(default=None, max_length=80)


class ShadowDatasetReplayRequest(BaseModel):
    dataset: Literal["cse18_known_test", "cse18_unseen_test", "ctu13_murlo_holdout", "ctu13_known_test", "cic17_known_test"] = "cse18_known_test"
    max_windows: int = Field(default=12, ge=1, le=40)
    start_offset: int = Field(default=0, ge=0, le=50000)


# ---------------------------------------------------------------------------
# Read-Only Intelligence, Provenance & Telemetry Endpoints
# ---------------------------------------------------------------------------

@router.get("/registry", summary="Research model inventory, hashes, compatibility and promotion governance")
def get_research_registry() -> dict[str, Any]:
    manifest = shadow_intelligence_service.registry.export_manifest()
    manifest["preprocessing_contracts"] = build_model_preprocessing_compatibility_matrix(
        shadow_intelligence_service.registry
    )
    return manifest


@router.get("/status", summary="Shadow service status and production isolation flags")
def get_shadow_status() -> dict[str, Any]:
    return shadow_intelligence_service.get_status()


@router.get("/health", summary="Shadow worker health, CPU/RAM/GPU headroom, queue & latency")
def get_shadow_health() -> dict[str, Any]:
    st = shadow_intelligence_service.get_status()
    return {
        "status": "EMERGENCY_LOCKED" if st["emergency_locked"] else ("ACTIVE" if st["effective_active"] else "STANDBY_DISABLED"),
        "safe_mode_enforced": is_safe_mode_enforced(),
        "production_isolation_enforced": True,
        "worker_health": {
            "queue_size": st["queue_size"],
            "max_queue_size": st["max_queue_size"],
            "queue_utilization_pct": st.get("queue_utilization_pct", 0.0),
            "microbatch_size": st.get("microbatch_size", 32),
            "mean_microbatch_size": st.get("mean_microbatch_size", 0.0),
            "total_requests": st.get("total_requests", 0),
            "completed_predictions": st.get("completed_predictions", 0),
            "abstained_count": st.get("abstained_count", 0),
            "ood_count": st.get("ood_count", 0),
            "coverage_pct": st.get("coverage_pct", 100.0),
            "dropped_queue_full": st["dropped_queue_full"],
            "error_count": st["error_count"],
            "compatibility_failures": st["compatibility_failures"],
            "last_error": st["last_error"],
        },
        "models": {
            "loaded_models": st["loaded_models"],
            "preprocessors_loaded": st.get("preprocessors_loaded", []),
            "last_preprocessing": st.get("last_preprocessing"),
            "last_domain_assessment": st.get("last_domain_assessment"),
            "max_loaded_models": st["max_loaded_models"],
            "candidate_f_loaded": st["candidate_f_loaded"],
            "device": st["device"],
        },
        "latency_ms": {
            "p50": st["latency_p50_ms"],
            "p95": st["latency_p95_ms"],
            "p99": st["latency_p99_ms"],
        },
        "resources": st["resources"],
        "storage": st["storage"],
    }


@router.get("/predictions", summary="Paginated latest shadow research predictions")
def get_shadow_predictions(
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0, le=5000),
    domain: str | None = Query(default=None, max_length=32),
    replay_session_id: str | None = Query(default=None, max_length=80),
    abstained_only: bool = Query(default=False),
) -> dict[str, Any]:
    return shadow_intelligence_service.store.query_predictions(
        limit=limit,
        offset=offset,
        domain=domain,
        replay_session_id=replay_session_id,
        abstained_only=abstained_only,
    )


@router.get("/trajectories", summary="Chronological historical risk, uncertainty and disagreement trajectories")
def get_shadow_trajectories(
    replay_session_id: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=100, ge=1, le=300),
) -> dict[str, Any]:
    pts = shadow_intelligence_service.store.query_trajectory(replay_session_id=replay_session_id, limit=limit)
    return {"count": len(pts), "replay_session_id": replay_session_id, "points": pts}


@router.get("/sessions", summary="Shadow replay session summaries")
def get_shadow_sessions(limit: int = Query(default=30, ge=1, le=100)) -> dict[str, Any]:
    sess = shadow_intelligence_service.store.query_session_summaries(limit=limit)
    return {"count": len(sess), "sessions": sess}


@router.get("/control-events", summary="Hash-linked shadow enable/disable/shutdown & compatibility events")
def get_shadow_control_events(limit: int = Query(default=30, ge=1, le=100)) -> dict[str, Any]:
    evs = shadow_intelligence_service.store.get_control_events(limit=limit)
    return {"count": len(evs), "events": evs}


@router.get("/comparisons", summary="Measured multi-model comparison, event KPIs & scientific provenance disclosures")
def get_research_comparisons() -> dict[str, Any]:
    fusion_eval = _read_json(REPO_ROOT / "TRINETRA_MULTI_MODEL_FUSION_EVALUATION.json") or {}
    comp_csv = _read_csv(REPO_ROOT / "TRINETRA_RISK_INTELLIGENCE_COMPARISON.csv")
    ev_csv = _read_csv(REPO_ROOT / "TRINETRA_EVENT_LEVEL_FORECASTING_METRICS.csv")
    cand_f_metrics = _read_json(REPO_ROOT / "TRINETRA_CANDIDATE_F_TRAINING_METRICS.json") or {}
    return {
        "governance": {
            "safe_mode": True,
            "all_candidates_unpromoted": True,
            "production_model": "artifacts/world_model/best_model.pt",
        },
        "provenance_disclosures": [
            "CIC-IDS2017 Protocol C unseen_anc_dev overlaps Protocol A tr_anc by 33,546 indices; benign_neg_ctrl overlaps val_es+calib.",
            "CIC-IDS2017 lacks synchronized wall-clock onset timestamps; multi-horizon pre-onset probabilities are disabled (N/A).",
            "CTU-13 Scenario 8 (Murlo) was exposed during Phase 6.2 D4 training, and strictly held out during E3, HistGBDT_CTU13, and Candidate F fitting.",
            "Candidate E1 zero-shot CSE-18 hazard scores act strictly as anomaly-coupled proxy scores (val_hazard == 0.0 during E1 training).",
            "ROC-AUC reflects rank ordering rather than classification accuracy; 39,040,445 raw flows represent corpus inventory, not independent IID samples.",
        ],
        "e2_ep1_vs_completed_on_val_es": fusion_eval.get("e2_ep1_vs_completed_on_val_es"),
        "e2_training_history": cand_f_metrics.get("e2_training_history"),
        "multi_horizon_preonset_vs_ongoing": fusion_eval.get("multi_horizon_preonset_vs_ongoing"),
        "robustness_stress_tests": fusion_eval.get("robustness_stress_tests"),
        "cpu_latency_benchmark": fusion_eval.get("cpu_latency_benchmark"),
        "comparison_table": comp_csv,
        "event_level_kpis": ev_csv,
    }


@router.get("/calibration", summary="Probability calibration comparison (Brier, ECE, NLL, Reliability Bins)")
def get_research_calibration() -> dict[str, Any]:
    import os
    fusion_eval = _read_json(REPO_ROOT / "TRINETRA_MULTI_MODEL_FUSION_EVALUATION.json") or {}
    from shield_rca.v3.core.portable_paths import get_default_research_root
    cache64 = Path(os.environ["TRINETRA_PHASE6_4_CACHE"]) if os.environ.get("TRINETRA_PHASE6_4_CACHE") else get_default_research_root("phase6_4_cache")
    audit = _read_json(cache64 / "audit_results.json") or {}
    return {
        "calibration_comparison": fusion_eval.get("calibration_comparison", {}),
        "causal_aci_session_reset": audit.get("aci_session_reset_audit"),
    }


@router.get("/candidate-g-research", summary="Phase 6.8.2 Candidate G multi-domain training, benchmarks, calibration, OOD & ablations")
def get_candidate_g_research() -> dict[str, Any]:
    train_metrics = _read_json(REPO_ROOT / "TRINETRA_CANDIDATE_G_TRAINING_METRICS.json") or {}
    gpu_bench = _read_json(REPO_ROOT / "TRINETRA_GPU_TRAINING_BENCHMARK.json") or {}
    eval_raw = _read_json(REPO_ROOT / "TRINETRA_PHASE6_8_2_EVAL_RAW.json") or {}
    comp_csv = _read_csv(REPO_ROOT / "TRINETRA_ADVANCED_WORLD_MODEL_COMPARISON.csv")
    ablation_csv = _read_csv(REPO_ROOT / "TRINETRA_MODEL_ABLATION_STUDY.csv")
    pre_onset = _read_json(REPO_ROOT / "TRINETRA_PRE_ONSET_FORECASTING_EVALUATION.json") or {}
    return {
        "governance": {
            "research_status": "RESEARCH_ONLY / SHADOW_ONLY",
            "safe_mode": True,
            "promoted_to_production": False,
            "auto_remediation_connected": False,
        },
        "training_metrics": train_metrics,
        "gpu_benchmark": gpu_bench,
        "evaluation": eval_raw,
        "model_comparison_csv": comp_csv,
        "ablation_study": ablation_csv,
        "pre_onset_evaluation": pre_onset,
    }


@router.get("/offline-simulations", summary="Verified isolated offline CyberHeal decision simulations")
def get_offline_simulations() -> dict[str, Any]:
    import os
    from shield_rca.v3.core.portable_paths import get_default_research_root
    cache64 = Path(os.environ["TRINETRA_PHASE6_4_CACHE"]) if os.environ.get("TRINETRA_PHASE6_4_CACHE") else get_default_research_root("phase6_4_cache")
    sim = _read_json(cache64 / "offline_sim_results.json")
    if sim is None:
        return {"simulation_only": True, "safe_mode_enforced": True, "scenarios": [], "note": "No offline simulation cache found."}
    return {**sim, "simulation_only": True}


@router.get("/export", summary="Authenticated bounded export of shadow telemetry predictions (JSON or CSV)")
def export_shadow_telemetry(
    request: Request,
    fmt: Literal["json", "csv"] = Query(default="json"),
    limit: int = Query(default=200, ge=1, le=500),
    domain: str | None = Query(default=None, max_length=32),
):
    _require_operator_auth(request)
    res = shadow_intelligence_service.store.query_predictions(limit=limit, offset=0, domain=domain)
    if fmt == "csv":
        buf = io.StringIO()
        items = res["items"]
        fields = [
            "prediction_id", "replay_session_id", "source_dataset", "domain", "observation_ts",
            "model_id", "current_attack_prob", "hazard_30s", "hazard_60s", "hazard_120s",
            "hazard_300s", "operational_risk", "evidence_reliability", "model_disagreement",
            "alert_recommendation", "abstention_status", "abstention_reason", "latency_ms",
            "evaluation_status", "created_at_utc",
        ]
        writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in items:
            writer.writerow(row)
        return PlainTextResponse(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="trinetra_shadow_telemetry.csv"'},
        )
    return JSONResponse(
        content={"exported_count": len(res["items"]), "safe_mode_enforced": True, "items": res["items"]},
        headers={"Content-Disposition": 'attachment; filename="trinetra_shadow_telemetry.json"'},
    )


# ---------------------------------------------------------------------------
# Authenticated Lifecycle Controls & Offline Replay Evaluation
# ---------------------------------------------------------------------------

@router.post("/enable", summary="Enable shadow intelligence for offline replay (Operator Auth)")
def enable_shadow(request: Request, body: ShadowControlRequest | None = None) -> dict[str, Any]:
    _require_operator_auth(request)
    b = body or ShadowControlRequest()
    try:
        return shadow_intelligence_service.enable(actor=b.actor, reason=b.reason)
    except ShadowServiceError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))


@router.post("/disable", summary="Disable shadow intelligence (Operator Auth)")
def disable_shadow(request: Request, body: ShadowControlRequest | None = None) -> dict[str, Any]:
    _require_operator_auth(request)
    b = body or ShadowControlRequest()
    return shadow_intelligence_service.disable(actor=b.actor, reason=b.reason)


@router.post("/emergency-shutdown", summary="Emergency shutdown unloading experimental models & locking shadow path")
def emergency_shutdown_shadow(request: Request, body: ShadowControlRequest | None = None) -> dict[str, Any]:
    _require_operator_auth(request)
    b = body or ShadowControlRequest(reason="Emergency shadow shutdown via SOC UI/API")
    return shadow_intelligence_service.emergency_shutdown(actor=b.actor, reason=b.reason)


@router.post("/clear-emergency", summary="Clear emergency shutdown lock (remains disabled until explicit enable)")
def clear_emergency_shadow(request: Request, body: ShadowControlRequest | None = None) -> dict[str, Any]:
    _require_operator_auth(request)
    b = body or ShadowControlRequest(reason="Emergency lock cleared by operator")
    return shadow_intelligence_service.clear_emergency_shutdown(actor=b.actor, reason=b.reason)


@router.post("/evaluate", summary="Run explicit isolated shadow prediction on a supplied telemetry window")
def evaluate_shadow_window(request: Request, body: ShadowEvaluateRequest) -> dict[str, Any]:
    _require_operator_auth(request)
    if not shadow_intelligence_service.enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Shadow mode is disabled or emergency-locked. Enable shadow mode before evaluating.",
        )
    res = shadow_intelligence_service.evaluate_sync(
        state_input=np.asarray(body.state_sequence, dtype=np.float32),
        domain=body.domain,
        replay_session_id=body.replay_session_id,
        source_dataset=body.source_dataset,
        observation_ts=body.observation_ts,
        has_valid_timestamps=body.has_valid_timestamps,
        model_override_id=body.model_override_id,
    )
    if res.get("evaluation_status") == "EVALUATION_REJECTED":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=res)
    return res


@router.post("/replay-dataset", summary="Replay bounded recorded benchmark windows through isolated shadow pipeline")
def replay_recorded_dataset(request: Request, body: ShadowDatasetReplayRequest) -> dict[str, Any]:
    _require_operator_auth(request)
    if not shadow_intelligence_service.enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Enable shadow mode first before starting recorded research replay.",
        )

    import os
    from shield_rca.v3.core.portable_paths import get_default_research_root
    prep62 = Path(os.environ["TRINETRA_PHASE6_2_PREPARED"]) if os.environ.get("TRINETRA_PHASE6_2_PREPARED") else get_default_research_root("phase6_2_materialized/prepared")
    prep63 = Path(os.environ["TRINETRA_PHASE6_3_PREPARED"]) if os.environ.get("TRINETRA_PHASE6_3_PREPARED") else get_default_research_root("phase6_3_prepared")
    ds_map = {
        "cse18_known_test": ("cse18", prep62 / "d2_cse18/z_states.npy", prep62 / "d2_cse18/masks.npy", prep63 / "d2_cse18/known_test_anc_dev.npy", prep63 / "d2_cse18/timestamps.npy"),
        "cse18_unseen_test": ("cse18", prep62 / "d2_cse18/z_states.npy", prep62 / "d2_cse18/masks.npy", prep63 / "d2_cse18/unseen_test_anc_dev.npy", prep63 / "d2_cse18/timestamps.npy"),
        "ctu13_murlo_holdout": ("ctu13", prep63 / "d4_ctu13/z_states.npy", prep63 / "d4_ctu13/masks.npy", prep63 / "d4_ctu13/fresh_murlo_anc.npy", prep63 / "d4_ctu13/timestamps.npy"),
        "ctu13_known_test": ("ctu13", prep63 / "d4_ctu13/z_states.npy", prep63 / "d4_ctu13/masks.npy", prep63 / "d4_ctu13/known_test_anc_dev.npy", prep63 / "d4_ctu13/timestamps.npy"),
        "cic17_known_test": ("cic17", prep62 / "d1_cic17/z_states.npy", prep62 / "d1_cic17/masks.npy", prep63 / "d1_cic17/test_anc_dev.npy", None),
    }
    dom, z_p, m_p, anc_p, ts_p = ds_map[body.dataset]
    if not z_p.is_file() or not anc_p.is_file():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Materialized recorded benchmark files unavailable locally for {body.dataset}.",
        )

    z_arr = np.load(z_p, mmap_mode="r")
    m_arr = np.load(m_p, mmap_mode="r")
    anc = np.load(anc_p, mmap_mode="r")
    ts_arr = np.load(ts_p, mmap_mode="r") if ts_p and ts_p.is_file() else None

    end = min(len(anc), body.start_offset + body.max_windows)
    sub_anc = anc[body.start_offset:end]
    sess_id = f"replay_{body.dataset}_{body.start_offset}"
    emitted: list[dict[str, Any]] = []
    for a in sub_anc:
        ai = int(a)
        if ai < 7:
            continue
        x_seq = np.array(z_arr[ai - 7 : ai + 1], dtype=np.float32)
        m_seq = np.array(m_arr[ai - 7 : ai + 1], dtype=np.float32)
        obs_ts = float(ts_arr[ai]) if ts_arr is not None else None
        out = shadow_intelligence_service.evaluate_sync(
            state_input=x_seq,
            obs_mask=m_seq,
            domain=dom,
            replay_session_id=sess_id,
            source_dataset=body.dataset,
            observation_ts=obs_ts,
            has_valid_timestamps=bool(ts_arr is not None),
        )
        emitted.append(out)

    return {
        "replay_session_id": sess_id,
        "dataset": body.dataset,
        "domain": dom,
        "windows_evaluated": len(emitted),
        "safe_mode_enforced": True,
        "production_unaffected": True,
        "latest": emitted[-1] if emitted else None,
        "predictions": emitted,
    }
