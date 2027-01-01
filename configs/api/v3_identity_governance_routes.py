"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.16 Identity Governance & Zero Trust."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v3.identity_governance import IdentityGovernanceService, discover_identity_providers
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats

v3_igv_router = APIRouter(
    prefix="/api/v3/identity-governance",
    tags=["V3 Enterprise Identity Protection & Governance"],
)

_ALLOWED_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


def _svc() -> IdentityGovernanceService:
    return IdentityGovernanceService()


class ImportReq(BaseModel):
    tenant_namespace: str = "tenant_syn_alpha"


class CampaignCreateReq(BaseModel):
    tenant_namespace: str = "tenant_syn_alpha"
    title: str = "Quarterly Access Review"
    reviewer_ref: str = "mgr_01"
    target_identity_ref: str


class CampaignDecisionReq(BaseModel):
    campaign_id: str
    decision: str = "APPROVED"
    operator: str = "mgr_01"
    rationale: str = "Reviewed fixture entitlement"


class ZeroTrustReq(BaseModel):
    identity_assurance: str | None = "HIGH"
    mfa_state: str | None = "ENFORCED"
    device_posture: str | None = "COMPLIANT"
    resource_sensitivity: str | None = "HIGH"
    authorized: bool | None = True
    evidence_stale: bool = False
    policy_conflict: bool = False
    is_emergency_break_glass: bool = False


@v3_igv_router.get("/overview")
async def igv_overview():
    return _svc().get_overview()


@v3_igv_router.get("/providers")
async def igv_providers():
    return {"items": discover_identity_providers()}


@v3_igv_router.get("/identities")
async def igv_identities(tenant_namespace: str | None = None):
    return {"items": _svc().db.list_identities(tenant_namespace)}


@v3_igv_router.post("/import-synthetic")
async def igv_import_synthetic(body: ImportReq):
    try:
        return _svc().import_synthetic_fixture(tenant_namespace=body.tenant_namespace)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_igv_router.get("/campaigns")
async def igv_campaigns():
    return {"items": _svc().db.list_campaigns()}


@v3_igv_router.post("/campaigns/create")
async def igv_create_campaign(body: CampaignCreateReq):
    return _svc().create_campaign(**body.model_dump())


@v3_igv_router.post("/campaigns/decide")
async def igv_decide_campaign(body: CampaignDecisionReq):
    try:
        return _svc().decide_campaign(body.campaign_id, body.decision, operator=body.operator, rationale=body.rationale)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@v3_igv_router.get("/policy-evals")
async def igv_policy_evals():
    return {"items": _svc().db.list_policy_evals()}


@v3_igv_router.post("/zero-trust/evaluate")
async def igv_zt_eval(body: ZeroTrustReq):
    return _svc().evaluate_zero_trust(body.model_dump())


@v3_igv_router.get("/digital-twin")
async def igv_twin():
    return _svc().get_twin_sim()


@v3_igv_router.get("/experiments")
async def igv_experiments():
    return {"items": _svc().db.list_experiments()}


@v3_igv_router.get("/audit")
async def igv_audit():
    return {"items": _svc().db.list_audit(limit=150)}


@v3_igv_router.get("/export-formats")
async def igv_export_formats():
    return {**get_supported_formats(), "specialized": ["markdown"]}


@v3_igv_router.get("/export/{fmt}")
async def igv_export(fmt: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    svc = _svc()
    if f == "markdown":
        lines = ["# TRINETRA Phase 9.16 IG01-IG60 Export", ""]
        for r in svc.db.list_experiments():
            lines.append(f"- `{r['id']}` ({r['evidence_class']}): **{r['status']}** — {r['title']}")
        return PlainTextResponse("\n".join(lines), media_type="text/markdown")
    if f not in _ALLOWED_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    ov = os.getenv("TRINETRA_IGV_EXPORT_DIR", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_export_root; root = Path(ov) if ov else get_default_export_root("phase9_16")
    root.mkdir(parents=True, exist_ok=True)
    out_path = root / f"igv_ig01_ig60.{f}"
    res = export_rows(
        svc.db.list_experiments() or [{"note": "empty"}],
        fmt=f,
        out_path=out_path,
        allowed_roots=[root],
        redact=True,
        title="TRINETRA Phase 9.16 Identity Governance IG01-IG60",
        source_id="identity_governance",
        dataset_version="igv-v3.16",
    )
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)


@v3_igv_router.post("/mutate-account")
async def igv_mutate_account_blocked(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(status_code=403, detail={"status": "BLOCKED_BY_ENVIRONMENT", "reason": "Real enterprise account mutations, password resets, and live directory queries are strictly disabled."})
