"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.3 Detection Engineering.

Namespace: /api/v3/detection
- Strictly offline, read-only parsing & compilation (pySigma, tomllib, yara-python).
- ZERO host scanning, ZERO kill_process execution, ZERO .crdownload renaming.
- All mutating endpoints enforce mandatory local operator token (HTTP 401).
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from api.security import verify_sensitive_operator_token
from shield_rca.v3.detection_engineering.service import DetectionEngineeringService

v3_detection_router = APIRouter(
    prefix="/api/v3/detection",
    tags=["V3 Detection Engineering"],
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


def _db_path() -> Path | None:
    ov = os.getenv("TRINETRA_DETECTION_DB_PATH", "").strip()
    return Path(ov) if ov else None


def _kg_db_path() -> Path | None:
    ov = os.getenv("TRINETRA_KG_DB_PATH", "").strip()
    return Path(ov) if ov else None


def _svc() -> DetectionEngineeringService:
    return DetectionEngineeringService(_dataset_root(), db_path=_db_path(), kg_db_path=_kg_db_path())


class RebuildCatalogRequest(BaseModel):
    max_sigma_ast: int = Field(default=300, ge=10, le=2000)
    max_yara_compile: int = Field(default=250, ge=10, le=1200)


class ReplayRunRequest(BaseModel):
    max_sigma_rules: int = Field(default=120, ge=10, le=500)
    include_duplicate_pass: bool = Field(default=False)


class AlertTransitionRequest(BaseModel):
    target_state: str = Field(..., min_length=3, max_length=24)
    actor: str = Field(default="operator", min_length=1, max_length=64)
    rationale: str = Field(..., min_length=3, max_length=500)


class SuppressionCreateRequest(BaseModel):
    rule_id: str = Field(..., min_length=1, max_length=128)
    host_pattern: str = Field(default="*", min_length=1, max_length=128)
    reason: str = Field(..., min_length=3, max_length=300)
    expires_at: str | None = Field(default=None, max_length=40)


class CustomRuleValidateRequest(BaseModel):
    rule_format: str = Field(..., pattern="^(SIGMA|SIGMA_YAML|CUSTOM_SIGMA|YARA|CUSTOM_YARA)$")
    title: str = Field(default="Draft Rule", min_length=1, max_length=200)
    content: str = Field(..., min_length=10, max_length=16000)
    save: bool = Field(default=False)


class CyberHealBridgeRequest(BaseModel):
    alert_id: str = Field(..., min_length=1, max_length=64)
    target_agent_context: str = Field(default="ThreatIntelAgent", min_length=1, max_length=64)


@v3_detection_router.get("/overview")
async def de_overview():
    return _svc().get_overview()


@v3_detection_router.get("/sources")
async def de_sources():
    return _svc().get_sources()


@v3_detection_router.post("/catalog/rebuild")
async def de_catalog_rebuild(body: RebuildCatalogRequest, request: Request):
    _require_operator_token(request)
    try:
        return _svc().rebuild_catalog(max_sigma_ast=body.max_sigma_ast, max_yara_compile=body.max_yara_compile)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@v3_detection_router.get("/rules")
async def de_rules(
    search: str = Query(default="", max_length=80),
    source_id: str = Query(default="", max_length=40),
    rule_format: str = Query(default="", max_length=32),
    severity: str = Query(default="", max_length=24),
    product: str = Query(default="", max_length=40),
    technique: str = Query(default="", max_length=20),
    limit: int = Query(default=40, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=50000),
):
    return _svc().list_rules(
        search=search, source_id=source_id, rule_format=rule_format,
        severity=severity, product=product, technique=technique,
        limit=limit, offset=offset,
    )


@v3_detection_router.get("/rules/{rule_uid:path}")
async def de_rule_detail(rule_uid: str):
    if len(rule_uid) > 160:
        raise HTTPException(status_code=400, detail="Rule UID too long.")
    item = _svc().get_rule(rule_uid)
    if not item:
        raise HTTPException(status_code=404, detail="Detection rule not found.")
    return item


@v3_detection_router.get("/coverage")
async def de_coverage():
    return _svc().get_coverage()


@v3_detection_router.get("/replay/runs")
async def de_replay_runs(limit: int = Query(default=20, ge=1, le=100)):
    return _svc().list_replay_runs(limit=limit)


@v3_detection_router.post("/replay/run")
async def de_replay_run(body: ReplayRunRequest, request: Request):
    _require_operator_token(request)
    return _svc().run_replay(max_sigma_rules=body.max_sigma_rules, include_duplicate_pass=body.include_duplicate_pass)


@v3_detection_router.post("/yara/fixture-test")
async def de_yara_fixture_test(request: Request):
    _require_operator_token(request)
    return _svc().run_yara_fixture_test()


@v3_detection_router.get("/alerts")
async def de_alerts(
    state: str = Query(default="", max_length=24),
    severity: str = Query(default="", max_length=24),
    search: str = Query(default="", max_length=80),
    limit: int = Query(default=50, ge=1, le=200),
):
    return _svc().list_alerts(state=state, severity=severity, search=search, limit=limit)


@v3_detection_router.get("/alerts/{alert_id}")
async def de_alert_detail(alert_id: str):
    item = _svc().get_alert(alert_id)
    if not item:
        raise HTTPException(status_code=404, detail="Alert not found.")
    return item


@v3_detection_router.post("/alerts/{alert_id}/transition")
async def de_alert_transition(alert_id: str, body: AlertTransitionRequest, request: Request):
    _require_operator_token(request)
    try:
        return _svc().transition_alert(alert_id, body.target_state, body.actor, body.rationale)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_detection_router.get("/suppressions")
async def de_suppressions(active_only: bool = Query(default=False)):
    return _svc().list_suppressions(active_only=active_only)


@v3_detection_router.post("/suppressions")
async def de_suppression_create(body: SuppressionCreateRequest, request: Request):
    _require_operator_token(request)
    return _svc().create_suppression(
        rule_id=body.rule_id, host_pattern=body.host_pattern,
        reason=body.reason, expires_at=body.expires_at,
    )


@v3_detection_router.delete("/suppressions/{suppression_id}")
async def de_suppression_deactivate(suppression_id: str, request: Request):
    _require_operator_token(request)
    ok = _svc().deactivate_suppression(suppression_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Suppression not found.")
    return {"deactivated": True, "suppression_id": suppression_id}


@v3_detection_router.get("/custom-rules")
async def de_custom_rules():
    return _svc().list_custom_rules()


@v3_detection_router.post("/custom-rules/validate")
async def de_custom_rule_validate(body: CustomRuleValidateRequest, request: Request):
    _require_operator_token(request)
    try:
        return _svc().validate_and_save_custom_rule(
            rule_format=body.rule_format, title=body.title, content=body.content, save=body.save,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_detection_router.get("/cyberheal/packets")
async def de_cyberheal_packets(limit: int = Query(default=50, ge=1, le=100)):
    return _svc().list_cyberheal_packets(limit=limit)


@v3_detection_router.get("/event-adapters")
async def de_event_adapters():
    return _svc().get_event_adapters()


@v3_detection_router.get("/events/sample")
async def de_events_sample(
    request: Request,
    source: str = Query(default="loghub_openssh", max_length=40),
    max_lines: int = Query(default=15, ge=1, le=50),
):
    _require_operator_token(request)
    return _svc().preview_normalized_events(source, max_lines=max_lines)


@v3_detection_router.get("/correlation/groups")
async def de_correlation_groups(window_seconds: int = Query(default=300, ge=10, le=3600)):
    return _svc().get_correlated_alert_groups(window_seconds=window_seconds)


@v3_detection_router.post("/cyberheal/bridge")
async def de_cyberheal_bridge(body: CyberHealBridgeRequest, request: Request):
    _require_operator_token(request)
    try:
        return _svc().build_cyberheal_packet(body.alert_id, body.target_agent_context)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
