"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.15 Endpoint Protection & Containment."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v3.endpoint_protection import EndpointProtectionService, discover_protection_providers
from shield_rca.v3.endpoint_protection.privacy import redact_sensitive
from shield_rca.v3.endpoint_protection.providers_and_posture import read_antivirus_health_safe
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats

v3_epr_router = APIRouter(
    prefix="/api/v3/endpoint-protection",
    tags=["V3 Endpoint Protection & Governed Containment"],
)

_ALLOWED_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


def _svc() -> EndpointProtectionService:
    return EndpointProtectionService()


class ProposalReq(BaseModel):
    target_fixture_id: str = "fix_benign_01"
    proposal_type: str = "FIXTURE_QUARANTINE"


class ProposalActionReq(BaseModel):
    proposal_id: str
    operator: str = "human_reviewer"


class ReviewReq(BaseModel):
    finding_id: str
    state: str = "FALSE_POSITIVE"
    operator: str = "human_reviewer"
    rationale: str = "Reviewed benign fixture"


@v3_epr_router.get("/overview")
async def epr_overview():
    return redact_sensitive(_svc().get_overview())


@v3_epr_router.get("/providers")
async def epr_providers():
    return {"items": discover_protection_providers()}


@v3_epr_router.get("/antivirus-health")
async def epr_av_health():
    return read_antivirus_health_safe()


@v3_epr_router.get("/firewall-sim")
async def epr_firewall_sim():
    return _svc().get_firewall_sim()


@v3_epr_router.get("/isolation-sim")
async def epr_isolation_sim():
    return _svc().get_isolation_sim()


@v3_epr_router.get("/proposals")
async def epr_proposals():
    return {"items": redact_sensitive(_svc().db.list_proposals())}


@v3_epr_router.post("/proposals/create")
async def epr_create_proposal(body: ProposalReq):
    return redact_sensitive(_svc().create_containment_proposal(**body.model_dump()))


@v3_epr_router.post("/proposals/{action}")
async def epr_transition_proposal(action: str, body: ProposalActionReq):
    if action not in {"approve", "reject", "quarantine", "restore"}:
        raise HTTPException(status_code=400, detail=f"Unsupported action: {action}")
    try:
        return redact_sensitive(_svc().transition_proposal(body.proposal_id, action, operator=body.operator))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_epr_router.get("/quarantine")
async def epr_quarantine():
    return {"items": _svc().db.list_quarantine()}


@v3_epr_router.get("/reviews")
async def epr_reviews():
    return {"items": _svc().db.list_reviews()}


@v3_epr_router.post("/reviews/transition")
async def epr_review_transition(body: ReviewReq):
    try:
        return _svc().review_finding(**body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@v3_epr_router.get("/experiments")
async def epr_experiments():
    return {"items": _svc().db.list_experiments()}


@v3_epr_router.get("/audit")
async def epr_audit():
    return {"items": _svc().db.list_audit(limit=150)}


@v3_epr_router.get("/export-formats")
async def epr_export_formats():
    return {**get_supported_formats(), "specialized": ["markdown"]}


@v3_epr_router.get("/export/{fmt}")
async def epr_export(fmt: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    svc = _svc()
    if f == "markdown":
        lines = ["# TRINETRA Phase 9.15 EP01-EP50 Export", ""]
        for r in svc.db.list_experiments():
            lines.append(f"- `{r['id']}` ({r['evidence_class']}): **{r['status']}** — {r['title']}")
        return PlainTextResponse("\n".join(lines), media_type="text/markdown")
    if f not in _ALLOWED_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    ov = os.getenv("TRINETRA_EPR_EXPORT_DIR", "").strip()
    from shield_rca.v3.core.portable_paths import get_default_export_root; root = Path(ov) if ov else get_default_export_root("phase9_15")
    root.mkdir(parents=True, exist_ok=True)
    out_path = root / f"epr_ep01_ep50.{f}"
    res = export_rows(
        svc.db.list_experiments() or [{"note": "empty"}],
        fmt=f,
        out_path=out_path,
        allowed_roots=[root],
        redact=True,
        title="TRINETRA Phase 9.15 Endpoint Protection EP01-EP50",
        source_id="endpoint_protection",
        dataset_version="epr-v3.15",
    )
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)


@v3_epr_router.post("/execute-host")
async def epr_execute_host_blocked(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(status_code=403, detail={"status": "BLOCKED_BY_ENVIRONMENT", "reason": "Real host AV, firewall, process, USB, and adapter modifications are strictly disabled."})
