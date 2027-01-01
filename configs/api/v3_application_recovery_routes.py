"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.12 Application & Service Self-Healing."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from api.security import verify_sensitive_operator_token
from shield_rca.v3.application_recovery.config_and_deps import validate_config_text
from shield_rca.v3.application_recovery.hardening import (
    InteractiveAppRecoveryStore,
    build_runtime_provisioning_guide,
    reconcile_ar01_ar40,
)
from shield_rca.v3.application_recovery.storage_and_service import ApplicationRecoveryService
from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats

v3_ar_router = APIRouter(
    prefix="/api/v3/application-recovery",
    tags=["V3 Application & Service Self-Healing"],
)

_ALLOWED_FMTS = frozenset({"csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf"})


def _svc() -> ApplicationRecoveryService:
    return ApplicationRecoveryService()


class ConfigCheckReq(BaseModel):
    fmt: str = "json"
    text: str
    required_keys: list[str] = []


@v3_ar_router.get("/overview")
async def ar_overview():
    return _svc().get_overview()


@v3_ar_router.get("/applications")
async def ar_applications():
    return {"items": _svc().get_applications()}


@v3_ar_router.get("/runtimes")
async def ar_runtimes():
    return {"items": _svc().get_runtimes()}


@v3_ar_router.get("/scenarios")
async def ar_scenarios():
    return {"items": _svc().get_scenarios()}


@v3_ar_router.get("/dependencies")
async def ar_dependencies():
    return _svc().get_dependency_graph()


@v3_ar_router.get("/predictive-maintenance")
async def ar_predictive():
    return _svc().get_predictive_maintenance()


@v3_ar_router.post("/validate-config")
async def ar_validate_config(body: ConfigCheckReq, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    return validate_config_text(body.fmt, body.text, required_keys=body.required_keys)


@v3_ar_router.get("/export-formats")
async def ar_export_formats():
    return get_supported_formats()


@v3_ar_router.get("/export/{fmt}")
async def ar_export(fmt: str, request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    f = fmt.strip().lower()
    if f not in _ALLOWED_FMTS:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
    ov = os.getenv("TRINETRA_AR_EXPORT_DIR", "").strip()
    if ov:
        root = Path(ov)
    else:
        from shield_rca.v3.core.portable_paths import get_portable_paths
        root = get_portable_paths().subdir("exports") / "application_recovery"
    root.mkdir(parents=True, exist_ok=True)
    out_path = root / f"application_recovery_ar01_ar40.{f}"
    res = export_rows(
        _svc().get_scenarios(), fmt=f, out_path=out_path, allowed_roots=[root], redact=True,
        title="TRINETRA Phase 9.12 Application Recovery AR01-AR40",
        source_id="application_recovery", dataset_version="app-recovery-v3.12",
    )
    if res.get("status") != "OK":
        raise HTTPException(status_code=500, detail=res)
    return FileResponse(path=str(out_path), filename=out_path.name)


@v3_ar_router.post("/execute-host")
async def ar_execute_host_blocked(request: Request):
    if not verify_sensitive_operator_token(request.headers):
        raise HTTPException(status_code=401, detail="Valid local operator token required.")
    raise HTTPException(status_code=403, detail={"status": "BLOCKED_BY_ENVIRONMENT", "reason": "Host application remediation is strictly disabled."})


# --- Phase 9.12.1 Interactive & Hardening Endpoints ---

class ArRegisterReq(BaseModel):
    app_name: str
    runtime_type: str = "Python"
    config_format: str = "json"
    owner_ref: str = "research_operator"


class ArPlanReq(BaseModel):
    fixture_id: str
    action_type: str = "RESTORE_FIXTURE_CONFIG"


class ArPlanIdReq(BaseModel):
    plan_id: str
    operator: str = "human_reviewer"
    reason: str = ""


def _istore() -> InteractiveAppRecoveryStore:
    return InteractiveAppRecoveryStore()


_AR_RECON_LOCK = threading.Lock()
_AR_RECON_COMPUTE_LOCK = threading.Lock()
_AR_RECON_CACHE: dict[str, object] = {
    "ts": 0.0,
    "computed_at_utc": None,
    "data": None,
    "generation": 0,
}
_AR_RECON_TTL_S = 120.0


def invalidate_ar_reconciliation_cache(reason: str = "manual") -> dict[str, object]:
    """Thread-safe invalidation for the read-only global AR01-AR40 reconciliation snapshot."""
    with _AR_RECON_LOCK:
        _AR_RECON_CACHE["ts"] = 0.0
        _AR_RECON_CACHE["computed_at_utc"] = None
        _AR_RECON_CACHE["data"] = None
        _AR_RECON_CACHE["generation"] = int(_AR_RECON_CACHE["generation"]) + 1
        gen = int(_AR_RECON_CACHE["generation"])
    return {"invalidated": True, "reason": reason, "generation": gen}


@v3_ar_router.get("/reconciliation")
def ar_reconciliation():
    # Single-flight AnyIO threadpool cache (never blocks event loop; never caches errors; global read-only scope)
    now = time.monotonic()
    with _AR_RECON_LOCK:
        cached = _AR_RECON_CACHE["data"]
        ts = float(_AR_RECON_CACHE["ts"])
        if cached is not None and (now - ts) < _AR_RECON_TTL_S:
            return {
                **cached,
                "cache_meta": {
                    "cached": True,
                    "computed_at_utc": _AR_RECON_CACHE["computed_at_utc"],
                    "age_s": round(now - ts, 3),
                    "ttl_s": _AR_RECON_TTL_S,
                    "generation": int(_AR_RECON_CACHE["generation"]),
                    "scope": "GLOBAL_READ_ONLY_FIXTURE",
                    "stale_policy": "NO_STALE_FALLBACK_ON_ERROR",
                },
            }

    with _AR_RECON_COMPUTE_LOCK:
        # Re-check after acquiring single-flight lock (prevents thundering herd)
        now = time.monotonic()
        with _AR_RECON_LOCK:
            cached = _AR_RECON_CACHE["data"]
            ts = float(_AR_RECON_CACHE["ts"])
            if cached is not None and (now - ts) < _AR_RECON_TTL_S:
                return {
                    **cached,
                    "cache_meta": {
                        "cached": True,
                        "computed_at_utc": _AR_RECON_CACHE["computed_at_utc"],
                        "age_s": round(now - ts, 3),
                        "ttl_s": _AR_RECON_TTL_S,
                        "generation": int(_AR_RECON_CACHE["generation"]),
                        "scope": "GLOBAL_READ_ONLY_FIXTURE",
                        "stale_policy": "NO_STALE_FALLBACK_ON_ERROR",
                    },
                }
        # Never cache exceptions — return structured offline/environment-safe availability error (DEF-9197-02)
        try:
            data = reconcile_ar01_ar40()
        except Exception:
            raise HTTPException(
                status_code=503,
                detail={
                    "status": "UNAVAILABLE",
                    "error_code": "RECOVERY_FIXTURE_UNAVAILABLE",
                    "message": "Application recovery reconciliation fixtures are unavailable in this runtime environment.",
                    "safe_mode": True,
                },
            )
        computed_utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        done_mono = time.monotonic()
        with _AR_RECON_LOCK:
            _AR_RECON_CACHE["ts"] = done_mono
            _AR_RECON_CACHE["computed_at_utc"] = computed_utc
            _AR_RECON_CACHE["data"] = data
            gen = int(_AR_RECON_CACHE["generation"])
        return {
            **data,
            "cache_meta": {
                "cached": False,
                "computed_at_utc": computed_utc,
                "age_s": 0.0,
                "ttl_s": _AR_RECON_TTL_S,
                "generation": gen,
                "scope": "GLOBAL_READ_ONLY_FIXTURE",
                "stale_policy": "NO_STALE_FALLBACK_ON_ERROR",
            },
        }


@v3_ar_router.get("/provisioning-guide")
async def ar_provisioning_guide():
    return {"items": build_runtime_provisioning_guide()}


@v3_ar_router.get("/interactive")
async def ar_interactive_state():
    return _istore().list_state()


@v3_ar_router.post("/interactive/register")
async def ar_interactive_register(body: ArRegisterReq):
    try:
        res = _istore().register_fixture(**body.model_dump())
        invalidate_ar_reconciliation_cache("interactive_register")
        return res
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@v3_ar_router.post("/interactive/plan")
async def ar_interactive_plan(body: ArPlanReq):
    try:
        return _istore().create_plan(**body.model_dump())
    except KeyError as e:
        raise HTTPException(status_code=404, detail=f"Unknown fixture: {e}")


@v3_ar_router.post("/interactive/guardian-review")
async def ar_interactive_guardian(body: ArPlanIdReq):
    try:
        return _istore().request_guardian_review(body.plan_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@v3_ar_router.post("/interactive/approve")
async def ar_interactive_approve(body: ArPlanIdReq):
    try:
        return _istore().approve_plan(body.plan_id, operator=body.operator)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@v3_ar_router.post("/interactive/reject")
async def ar_interactive_reject(body: ArPlanIdReq):
    try:
        return _istore().reject_plan(body.plan_id, operator=body.operator, reason=body.reason or "Rejected")
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@v3_ar_router.post("/interactive/execute")
async def ar_interactive_execute(body: ArPlanIdReq):
    try:
        res = _istore().execute_and_verify(body.plan_id)
        invalidate_ar_reconciliation_cache("interactive_execute")
        return res
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@v3_ar_router.post("/interactive/rollback")
async def ar_interactive_rollback(body: ArPlanIdReq):
    try:
        res = _istore().rollback_plan(body.plan_id, operator=body.operator)
        invalidate_ar_reconciliation_cache("interactive_rollback")
        return res
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))

