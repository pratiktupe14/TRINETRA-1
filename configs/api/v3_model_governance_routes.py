"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.18 Model Governance & Continuous Learning."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v3.model_governance import ModelGovernanceService
from shield_rca.v3.model_governance.config import DataQualityStatus
from shield_rca.v3.model_governance.learning_and_bridges import create_training_proposal
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats

v3_mlg_router = APIRouter(
    prefix="/api/v3/model-governance",
    tags=["V3 AI Model Governance & Continuous Learning"],
)

_ALLOWED_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


def _svc() -> ModelGovernanceService:
    return ModelGovernanceService()


class ProposalReq(BaseModel):
    target_model_id: str = "p99bc_b6_ridge_residual_k1_cic17"
    dataset_id: str = "cic17_280d_wed"
    feature_contract: str = "network_state_280d"
    trigger_reason: str = "DATA_DRIFT_REVIEW"


class PromoteReq(BaseModel):
    model_id: str = "p99bc_b6_ridge_residual_k1_cic17"
    target_scope: str = "RESEARCH_ONLY"


class RollbackReq(BaseModel):
    restore_to: str = "B0_Persistence_ref"
    reason: str = "Operator research rollback"


@v3_mlg_router.get("/overview")
async def mlg_overview():
    return _svc().get_overview()


@v3_mlg_router.get("/models")
async def mlg_models():
    return {"items": _svc().db.list_models(limit=200)}


@v3_mlg_router.get("/versions")
async def mlg_versions(model_id: str | None = None):
    return {"items": _svc().db.list_versions(model_id=model_id)}


@v3_mlg_router.get("/model-cards")
async def mlg_model_cards():
    return {"items": _svc().get_model_cards()}


@v3_mlg_router.get("/datasets")
async def mlg_datasets():
    return {"items": _svc().db.list_datasets()}


@v3_mlg_router.get("/features")
async def mlg_features():
    return {"items": _svc().db.list_features()}


@v3_mlg_router.get("/resources")
async def mlg_resources():
    from shield_rca.v3.model_governance.learning_and_bridges import assess_training_resources
    return assess_training_resources()


@v3_mlg_router.get("/results")
async def mlg_results():
    return _svc()._manifest()


@v3_mlg_router.get("/reconciliation-p9171")
async def mlg_recon():
    from shield_rca.v3.model_governance.storage_and_service import (
        benchmark_udt_densities,
        reconcile_phase9_17_1_domains,
    )
    return {"domains": reconcile_phase9_17_1_domains(), "density_benchmarks": benchmark_udt_densities()}


@v3_mlg_router.get("/historical-p99")
async def mlg_hist_p99():
    return _svc().get_historical_p99()


@v3_mlg_router.get("/phase9-18-1")
async def mlg_p918_1():
    import json
    from pathlib import Path
    from shield_rca.v3.core.portable_paths import get_default_research_root; mp = get_default_research_root("phase9_18_1/manifests/phase9_18_1_results.json")
    from shield_rca.v3.core.portable_paths import get_default_research_root; rp = get_default_research_root("phase9_18_1/evaluation/rv01_rv60_results.json")
    from shield_rca.v3.core.portable_paths import get_default_research_root; fp = get_default_research_root("phase9_18_1/figures/figures_catalog.json")
    return {
        "manifest": json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {},
        "rv_counts": (json.loads(rp.read_text(encoding="utf-8")).get("counts", {}) if rp.exists() else {}),
        "figures": json.loads(fp.read_text(encoding="utf-8")) if fp.exists() else [],
    }


@v3_mlg_router.get("/interventions")
async def mlg_interventions():
    return _svc().get_intervention_audit()


@v3_mlg_router.get("/proposals")
async def mlg_proposals():
    return {"items": _svc().db.list_proposals()}


@v3_mlg_router.post("/proposals/create")
async def mlg_create_proposal(body: ProposalReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    svc = _svc()
    prop = create_training_proposal(
        proposal_id=f"tp_{len(svc.db.list_proposals()) + 1:03d}",
        target_model_id=body.target_model_id,
        dataset_id=body.dataset_id,
        feature_contract=body.feature_contract,
        trigger_reason=body.trigger_reason,
        quality_status=DataQualityStatus.PASS,
        operator_authorized=False,
    )
    d = prop.model_dump()
    svc.db.save_proposal(d)
    svc.db.log_audit("PROPOSAL_CREATED", "operator", f"{prop.proposal_id} status={prop.status} auto_started=False")
    return d


@v3_mlg_router.get("/promotions")
async def mlg_promotions():
    return {"items": _svc().db.list_promotions(), "pointer": _svc().db.get_pointer()}


@v3_mlg_router.post("/promotions/evaluate")
async def mlg_promote(body: PromoteReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    dec = _svc().evaluate_promotion(body.model_id, body.target_scope, "operator")
    if body.target_scope.upper() != "RESEARCH_ONLY":
        raise HTTPException(status_code=403, detail=dec)
    return dec


@v3_mlg_router.get("/rollbacks")
async def mlg_rollbacks():
    return {"items": _svc().db.list_rollbacks(), "pointer": _svc().db.get_pointer()}


@v3_mlg_router.post("/rollbacks/execute")
async def mlg_rollback_exec(body: RollbackReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    return _svc().db.rollback_research_pointer(body.restore_to, body.reason, "operator")


@v3_mlg_router.get("/experiments")
async def mlg_experiments():
    return {"items": _svc().db.list_experiments()}


@v3_mlg_router.get("/audit")
async def mlg_audit():
    return {"items": _svc().db.list_audit(limit=150)}


@v3_mlg_router.get("/download-binary/{model_id}")
async def mlg_block_binary(model_id: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(status_code=403, detail={"status": "BLOCKED_BY_POLICY", "reason": "Unrestricted model binary download is disabled."})


@v3_mlg_router.get("/export-formats")
async def mlg_export_formats():
    return {**get_supported_formats(), "specialized": ["markdown"]}


@v3_mlg_router.get("/export/{fmt}")
async def mlg_export(fmt: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    svc = _svc()
    if f == "markdown":
        lines = ["# TRINETRA Phase 9.18 ML01-ML80 Governance Export", ""]
        for r in svc.db.list_experiments():
            lines.append(f"- `{r['id']}` ({r['evidence_class']}): **{r['status']}** — {r['title']}")
        return PlainTextResponse("\n".join(lines), media_type="text/markdown")
    if f not in _ALLOWED_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    ov = os.getenv("TRINETRA_MLG_EXPORT_DIR", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_export_root; root = Path(ov) if ov else get_default_export_root("phase9_18")
    root.mkdir(parents=True, exist_ok=True)
    out_path = root / f"mlg_ml01_ml80.{f}"
    res = export_rows(
        svc.db.list_experiments() or [{"note": "empty"}],
        fmt=f,
        out_path=out_path,
        allowed_roots=[root],
        redact=True,
        title="TRINETRA Phase 9.18 Model Governance ML01-ML80",
        source_id="model_governance",
        dataset_version="mlg-v3.18",
    )
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)


# --- Phase 9.19.4: Optional Offline AI Model Pack Management ---

class AIPackPathReq(BaseModel):
    pack_dir: str


@v3_mlg_router.get("/ai-pack/status")
def mlg_ai_pack_status():
    from shield_rca.v3.desktop.offline_ai_pack import OfflineAIPackManager
    return OfflineAIPackManager().get_status()


@v3_mlg_router.post("/ai-pack/validate")
def mlg_ai_pack_validate(body: AIPackPathReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    from shield_rca.v3.desktop.offline_ai_pack import OfflineAIPackManager
    return OfflineAIPackManager().validate_pack(body.pack_dir)


@v3_mlg_router.post("/ai-pack/register")
def mlg_ai_pack_register(body: AIPackPathReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    from shield_rca.v3.desktop.offline_ai_pack import OfflineAIPackManager
    res = OfflineAIPackManager().register_pack(body.pack_dir)
    if res.get("status") != "REGISTERED":
        raise HTTPException(status_code=400, detail=res)
    return res


@v3_mlg_router.post("/ai-pack/rollback")
def mlg_ai_pack_rollback(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    from shield_rca.v3.desktop.offline_ai_pack import OfflineAIPackManager
    return OfflineAIPackManager().rollback_registration()


@v3_mlg_router.delete("/ai-pack")
def mlg_ai_pack_unregister(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    from shield_rca.v3.desktop.offline_ai_pack import OfflineAIPackManager
    return OfflineAIPackManager().unregister_pack(remove_files=False)


# --- Phase 9.19.5: Resource-Aware Offline AI Inference Runtime ---

_INF_RUNTIME = None


def _get_inf_runtime():
    global _INF_RUNTIME
    if _INF_RUNTIME is None:
        from shield_rca.v3.desktop.offline_inference_runtime import OfflineInferenceRuntime
        _INF_RUNTIME = OfflineInferenceRuntime()
    return _INF_RUNTIME


class AIPackZipReq(BaseModel):
    zip_path: str
    confirmed: bool = False


class ModelIdReq(BaseModel):
    model_id: str


class InferReq(BaseModel):
    model_id: str
    input_vector: list[float] | None = None
    seed: int = 42


@v3_mlg_router.post("/ai-pack/install-zip")
def mlg_ai_pack_install_zip(body: AIPackZipReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    from shield_rca.v3.desktop.offline_ai_pack import OfflineAIPackManager
    if not body.confirmed:
        raise HTTPException(status_code=400, detail="Explicit confirmation (confirmed=true) required.")
    res = OfflineAIPackManager().install_pack_from_zip(body.zip_path, confirmed=True)
    if res.get("status") != "REGISTERED":
        raise HTTPException(status_code=400, detail=res)
    return res


@v3_mlg_router.get("/ai-pack/runtime")
def mlg_ai_runtime_status():
    return _get_inf_runtime().get_runtime_status()


@v3_mlg_router.get("/ai-pack/models")
def mlg_ai_pack_models():
    return _get_inf_runtime().list_models()


@v3_mlg_router.get("/ai-pack/history")
def mlg_ai_pack_history(limit: int = 30):
    return {"items": _get_inf_runtime().get_history(limit=limit)}


@v3_mlg_router.post("/ai-pack/load")
def mlg_ai_pack_load(body: ModelIdReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    try:
        return _get_inf_runtime().load_model(body.model_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_mlg_router.post("/ai-pack/unload")
def mlg_ai_pack_unload(body: ModelIdReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    return _get_inf_runtime().unload_model(body.model_id)


@v3_mlg_router.post("/ai-pack/infer")
def mlg_ai_pack_infer(body: InferReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    try:
        return _get_inf_runtime().run_inference(body.model_id, input_vector=body.input_vector, seed=body.seed)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
