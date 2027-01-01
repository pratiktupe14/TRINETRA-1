"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.2 Threat Intelligence.

Namespace: /api/v3/threat-intelligence
- Metadata-only malware lookup (ZERO downloads, ZERO execution).
- Offline indicator validation & URL defanging (ZERO network lookups).
- Advisory-only bridge & confidence assessment; mutations require local operator token (401).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from api.security import verify_sensitive_operator_token
from shield_rca.v3.threat_intelligence.confidence import assess_evidence_confidence
from shield_rca.v3.threat_intelligence.cyberheal_bridge import build_threat_intel_bridge_packet
from shield_rca.v3.threat_intelligence.service import ThreatIntelligenceService

v3_threat_intel_router = APIRouter(
    prefix="/api/v3/threat-intelligence",
    tags=["V3 Threat Intelligence"],
)


def _require_operator_token(request: Request) -> None:
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")


def _dataset_root() -> Path | None:
    env = os.getenv("TRINETRA_DATASET_ROOT", "").strip()
    if env:
        p = Path(env)
        return p if p.exists() else None
    from shield_rca.v3.core.portable_paths import get_default_dataset_root; default = get_default_dataset_root()
    return default if default.exists() else None


def _svc() -> ThreatIntelligenceService:
    return ThreatIntelligenceService(_dataset_root())


class ConfidenceRequest(BaseModel):
    evidence_items: list[dict[str, Any]] = Field(default_factory=list, max_length=50)


class BridgePreviewRequest(BaseModel):
    subject_id: str = Field(..., min_length=1, max_length=128)
    knowledge_refs: list[str] = Field(default_factory=list, max_length=30)
    confidence_category: str = Field(default="UNKNOWN", max_length=24)
    freshness_state: str = Field(default="UNKNOWN", max_length=24)


@v3_threat_intel_router.get("/overview")
async def ti_overview():
    return _svc().get_overview()


@v3_threat_intel_router.get("/sources")
async def ti_sources():
    return _svc().get_sources_status()


@v3_threat_intel_router.get("/attack")
async def ti_attack(
    domain: str = Query(default="ENTERPRISE", pattern="^(ENTERPRISE|ICS|MOBILE)$"),
    search: str = Query(default="", max_length=80),
    limit: int = Query(default=40, ge=1, le=100),
):
    return _svc().list_attack(domain=domain, search=search, limit=limit)


@v3_threat_intel_router.get("/d3fend")
async def ti_d3fend(
    search: str = Query(default="", max_length=80),
    limit: int = Query(default=40, ge=1, le=100),
):
    return _svc().list_d3fend(search=search, limit=limit)


@v3_threat_intel_router.get("/capec")
async def ti_capec(
    search: str = Query(default="", max_length=80),
    limit: int = Query(default=40, ge=1, le=100),
):
    return _svc().list_capec(search=search, limit=limit)


@v3_threat_intel_router.get("/malware-metadata")
async def ti_malware_metadata(
    search: str = Query(default="", max_length=80),
    limit: int = Query(default=40, ge=1, le=100),
):
    return _svc().list_malware_metadata(search=search, limit=limit)


@v3_threat_intel_router.get("/indicators/lookup")
async def ti_indicator_lookup(value: str = Query(..., min_length=1, max_length=256)):
    return _svc().lookup_indicator_offline(value)


@v3_threat_intel_router.get("/defensive-coverage")
async def ti_defensive_coverage():
    return _svc().get_defensive_coverage()


@v3_threat_intel_router.get("/timeline")
async def ti_timeline(limit: int = Query(default=40, ge=1, le=100)):
    return _svc().get_timeline(limit=limit)


@v3_threat_intel_router.post("/confidence/assess")
async def ti_confidence_assess(body: ConfidenceRequest, request: Request):
    _require_operator_token(request)
    return assess_evidence_confidence(body.evidence_items)


@v3_threat_intel_router.post("/bridge/preview")
async def ti_bridge_preview(body: BridgePreviewRequest, request: Request):
    _require_operator_token(request)
    return build_threat_intel_bridge_packet(
        subject_id=body.subject_id,
        knowledge_refs=body.knowledge_refs,
        confidence_category=body.confidence_category,
        freshness_state=body.freshness_state,
    )
