"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.0D Data Engineering.

Namespace: /api/v3/data-engineering
- Read-only metadata & bounded DuckDB/Polars analytical summaries.
- ZERO arbitrary SQL, ZERO shell execution, ZERO arbitrary filesystem paths.
- Mutating job lifecycle endpoints enforce mandatory local operator token (HTTP 401).
- Never modifies raw datasets, operational cyberheal.db, or protected model artifacts.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from api.security import verify_sensitive_operator_token
from shield_rca.v3.core.exceptions import V3PathSecurityError, V3ProtectedPathError
from shield_rca.v3.data_engineering.adapters import DATASET_ADAPTERS
from shield_rca.v3.data_engineering.jobs import ProcessingJobStore
from shield_rca.v3.data_engineering.quality import assess_parquet_quality, prepare_lazy_summary
from shield_rca.v3.data_engineering.schemas import list_schemas
from shield_rca.v3.data_engineering.benchmark_reconciliation import reconcile_phase9_0d_ratios
from shield_rca.v3.data_engineering.job_lifecycle import InvalidJobTransitionError, JobState
from shield_rca.v3.data_engineering.job_repository import JobRepository
from shield_rca.v3.data_engineering.resource_governor import ResourceGovernor
from shield_rca.v3.data_engineering.semantic_schemas import list_semantic_schemas
from shield_rca.v3.data_engineering.service import (
    get_overview,
    load_processed_manifest,
    query_parquet_summary_duckdb,
    scan_processed_parquet,
)

v3_data_engineering_router = APIRouter(
    prefix="/api/v3/data-engineering",
    tags=["V3 Data Engineering"],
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


def _processed_root() -> Path | None:
    dr = _dataset_root()
    return (dr / "12_processed") if dr else None


def _parquet_root() -> Path | None:
    pr = _processed_root()
    return (pr / "parquet") if pr else None


def _job_store() -> ProcessingJobStore:
    override = os.getenv("TRINETRA_DE_JOBS_DB", "").strip()
    if override:
        return ProcessingJobStore(Path(override))
    pr = _processed_root()
    if pr is not None:
        return ProcessingJobStore(pr / "manifests" / "de_jobs.sqlite")
    raise HTTPException(status_code=503, detail="Dataset root is not configured for job tracking.")


def _resolve_approved_parquet(relative_path: str) -> Path:
    pq_root = _parquet_root()
    if pq_root is None or not pq_root.exists():
        raise HTTPException(status_code=404, detail="Processed Parquet directory not found.")
    norm = relative_path.replace("\\", "/").lstrip("/")
    if ".." in norm.split("/") or not norm.lower().endswith(".parquet"):
        raise HTTPException(status_code=400, detail="Invalid Parquet relative path.")
    candidate = (pq_root / norm).resolve()
    root_res = pq_root.resolve()
    try:
        candidate.relative_to(root_res)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Path escapes approved Parquet root.") from exc
    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(status_code=404, detail="Approved Parquet artifact not found.")
    return candidate


class StartJobRequest(BaseModel):
    adapter_id: str = Field(..., min_length=2, max_length=64)
    max_rows: int = Field(default=2000, ge=1, le=50000)


@v3_data_engineering_router.get("/overview")
async def de_overview():
    return get_overview(_dataset_root())


@v3_data_engineering_router.get("/schemas")
async def de_schemas():
    items = list_schemas()
    return {"items": items, "total": len(items)}


@v3_data_engineering_router.get("/adapters")
async def de_adapters(domain: str = Query(default="")):
    items = DATASET_ADAPTERS
    if domain.strip():
        dom = domain.strip().upper()
        items = [a for a in items if a["domain"].upper() == dom]
    return {"items": items, "total": len(items)}


@v3_data_engineering_router.get("/artifacts")
async def de_artifacts():
    pq_root = _parquet_root()
    items = scan_processed_parquet(pq_root) if pq_root else []
    return {
        "processed_root_configured": pq_root is not None,
        "total_count": len(items),
        "total_bytes": sum(i["size_bytes"] for i in items),
        "items": items,
    }


@v3_data_engineering_router.get("/quality")
async def de_quality(limit: int = Query(default=10, ge=1, le=20)):
    pq_root = _parquet_root()
    artifacts = scan_processed_parquet(pq_root)[:limit] if pq_root else []
    reports: list[dict[str, Any]] = []
    for a in artifacts:
        target = pq_root / a["relative_path"]
        try:
            q = assess_parquet_quality(target)
            q["relative_path"] = a["relative_path"]
            reports.append(q)
        except Exception as exc:
            reports.append({"relative_path": a["relative_path"], "error": str(exc)})
    return {"items": reports, "total": len(reports)}


@v3_data_engineering_router.get("/statistics")
async def de_statistics():
    dr = _dataset_root()
    mf = load_processed_manifest(dr)
    pq_root = _parquet_root()
    artifacts = scan_processed_parquet(pq_root) if pq_root else []
    by_domain: dict[str, int] = {}
    for a in DATASET_ADAPTERS:
        by_domain[a["domain"]] = by_domain.get(a["domain"], 0) + 1
    return {
        "adapters_total": len(DATASET_ADAPTERS),
        "adapters_by_domain": by_domain,
        "schemas_total": len(list_schemas()),
        "parquet_files": len(artifacts),
        "parquet_total_bytes": sum(a["size_bytes"] for a in artifacts),
        "processed_total_rows": mf.get("total_rows", 0),
        "compression": mf.get("compression", "zstd"),
        "epss_sample_scaler_demo": mf.get("epss_sample_scaler_demo"),
    }


@v3_data_engineering_router.get("/provenance")
async def de_provenance():
    mf = load_processed_manifest(_dataset_root())
    return {
        "phase": mf.get("phase", "9.0D"),
        "status": mf.get("status", "EMPTY"),
        "generated_at": mf.get("generated_at"),
        "total_rows": mf.get("total_rows", 0),
        "total_output_bytes": mf.get("total_output_bytes", 0),
        "items": mf.get("items", []),
    }


@v3_data_engineering_router.get("/jobs")
async def de_jobs(limit: int = Query(default=50, ge=1, le=200)):
    try:
        store = _job_store()
        items = store.list_jobs(limit=limit)
    except HTTPException:
        return {"items": [], "total": 0, "status": "UNCONFIGURED"}
    return {"items": items, "total": len(items), "status": "OK"}


@v3_data_engineering_router.get("/analytics/summary")
async def de_analytics_summary(
    relative_path: str = Query(default=""),
    group_col: str = Query(default=""),
):
    pq_root = _parquet_root()
    artifacts = scan_processed_parquet(pq_root) if pq_root else []
    if not artifacts:
        return {"status": "EMPTY", "items": [], "selected": None, "groups": []}
    rel = relative_path.strip() or artifacts[0]["relative_path"]
    target = _resolve_approved_parquet(rel)
    summary = query_parquet_summary_duckdb(target, memory_limit="256MB", threads=2)
    groups: list[dict[str, Any]] = []
    allowed_cols = {c["name"] for c in summary["columns"]}
    if group_col.strip() and group_col.strip() in allowed_cols:
        groups = prepare_lazy_summary(target, group_col.strip())
    return {
        "status": "OK",
        "available_artifacts": [a["relative_path"] for a in artifacts],
        "selected": rel,
        "summary": summary,
        "group_col": group_col.strip() or None,
        "groups": groups,
    }


@v3_data_engineering_router.post("/jobs/start")
async def de_start_job(body: StartJobRequest, request: Request):
    _require_operator_token(request)
    adapter = next((a for a in DATASET_ADAPTERS if a["adapter_id"] == body.adapter_id), None)
    if adapter is None:
        raise HTTPException(status_code=404, detail=f"Unknown adapter_id: {body.adapter_id}")
    if adapter["mode"] == "NO_EXECUTION":
        raise HTTPException(status_code=400, detail="Code security benchmark sources are NO_EXECUTION isolated.")
    try:
        store = _job_store()
        job_id = f"job_{body.adapter_id}_{uuid.uuid4().hex[:8]}"
        store.upsert_job(
            job_id=job_id,
            adapter_id=body.adapter_id,
            status="QUEUED",
            checkpoint_row=0,
            total_rows=body.max_rows,
            provenance={"requested_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "mode": adapter["mode"]},
        )
        return {"job_id": job_id, "adapter_id": body.adapter_id, "status": "QUEUED", "max_rows": body.max_rows}
    except (V3ProtectedPathError, V3PathSecurityError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_data_engineering_router.post("/jobs/{job_id}/pause")
async def de_pause_job(job_id: str, request: Request):
    _require_operator_token(request)
    store = _job_store()
    existing = next((j for j in store.list_jobs(200) if j["job_id"] == job_id), None)
    if not existing:
        raise HTTPException(status_code=404, detail="Job not found.")
    store.upsert_job(
        job_id=job_id,
        adapter_id=existing["adapter_id"],
        status="PAUSED",
        checkpoint_row=existing["checkpoint_row"],
        total_rows=existing["total_rows"],
        provenance=existing.get("provenance"),
    )
    return {"job_id": job_id, "status": "PAUSED"}


@v3_data_engineering_router.post("/jobs/{job_id}/resume")
async def de_resume_job(job_id: str, request: Request):
    _require_operator_token(request)
    store = _job_store()
    existing = next((j for j in store.list_jobs(200) if j["job_id"] == job_id), None)
    if not existing:
        raise HTTPException(status_code=404, detail="Job not found.")
    store.upsert_job(
        job_id=job_id,
        adapter_id=existing["adapter_id"],
        status="RESUMED",
        checkpoint_row=existing["checkpoint_row"],
        total_rows=existing["total_rows"],
        provenance=existing.get("provenance"),
    )
    return {"job_id": job_id, "status": "RESUMED"}


@v3_data_engineering_router.post("/jobs/{job_id}/cancel")
async def de_cancel_job(job_id: str, request: Request):
    _require_operator_token(request)
    store = _job_store()
    existing = next((j for j in store.list_jobs(200) if j["job_id"] == job_id), None)
    if not existing:
        raise HTTPException(status_code=404, detail="Job not found.")
    store.upsert_job(
        job_id=job_id,
        adapter_id=existing["adapter_id"],
        status="CANCELLED",
        checkpoint_row=existing["checkpoint_row"],
        total_rows=existing["total_rows"],
        provenance=existing.get("provenance"),
    )
    return {"job_id": job_id, "status": "CANCELLED"}


# ---------------------------------------------------------------------------
# Phase 9.0E: Worker Monitor, Semantic Knowledge, Relationships & Lineage
# ---------------------------------------------------------------------------

def _job_repo() -> JobRepository:
    override = os.getenv("TRINETRA_DE_JOBS_V2_DB", "").strip()
    if override:
        return JobRepository(Path(override))
    pr = _processed_root()
    if pr is not None:
        return JobRepository(pr / "processing_metadata" / "de_jobs_v2.sqlite")
    raise HTTPException(status_code=503, detail="Dataset root is not configured for worker job repository.")


def _load_semantic_manifest() -> dict[str, Any]:
    pr = _processed_root()
    if pr is None:
        return {"status": "UNCONFIGURED", "items": []}
    mf = pr / "manifests" / "semantic_knowledge_manifest_v3_1.json"
    if not mf.exists():
        return {"status": "EMPTY", "items": []}
    try:
        return json.loads(mf.read_text(encoding="utf-8"))
    except Exception:
        return {"status": "ERROR", "items": []}


class CreateWorkerJobRequest(BaseModel):
    adapter_id: str = Field(..., min_length=2, max_length=64)
    processing_scope: str = Field(default="BOUNDED_SAMPLE", pattern="^(FULL_DATASET|BOUNDED_SAMPLE|SYNTHETIC_FIXTURE)$")
    max_rows: int = Field(default=2000, ge=1, le=50000)
    idempotency_key: str | None = Field(default=None, max_length=128)


class TransitionWorkerJobRequest(BaseModel):
    target_state: str = Field(..., min_length=3, max_length=32)
    stage: str | None = Field(default=None, max_length=64)


@v3_data_engineering_router.get("/resources")
async def de_resources():
    adm = ResourceGovernor().evaluate(active_workers=0)
    return {"allowed": adm.allowed, "status": adm.status, "reasons": adm.reasons, "snapshot": adm.snapshot}


@v3_data_engineering_router.get("/worker/status")
async def de_worker_status():
    adm = ResourceGovernor().evaluate(active_workers=0)
    try:
        repo = _job_repo()
        jobs = repo.list_jobs(limit=100)
    except HTTPException:
        jobs = []
    by_state: dict[str, int] = {}
    for j in jobs:
        by_state[j["status"]] = by_state.get(j["status"], 0) + 1
    active = next((j for j in jobs if j["status"] == JobState.RUNNING.value), None)
    latest_cp = None
    if active:
        try:
            latest_cp = _job_repo().get_latest_checkpoint(active["job_id"])
        except Exception:
            latest_cp = None
    return {
        "worker_mode": "SINGLE_WORKER_GOVERNED",
        "active_job": active,
        "latest_checkpoint": latest_cp,
        "queue_length": by_state.get(JobState.QUEUED.value, 0),
        "resource_blocked_count": by_state.get(JobState.RESOURCE_BLOCKED.value, 0),
        "counts_by_state": by_state,
        "resource_admission": {"allowed": adm.allowed, "status": adm.status, "reasons": adm.reasons, "snapshot": adm.snapshot},
        "safe_mode": True,
        "physical_host_remediation": "HOST_DISABLED",
        "level4_autonomy": "DESIGN_ONLY_DISABLED",
    }


@v3_data_engineering_router.get("/worker/jobs")
async def de_worker_jobs(status: str = Query(default=""), limit: int = Query(default=50, ge=1, le=200)):
    try:
        repo = _job_repo()
        items = repo.list_jobs(status=status.strip().upper() or None, limit=limit)
    except HTTPException:
        return {"items": [], "total": 0, "status": "UNCONFIGURED"}
    return {"items": items, "total": len(items), "status": "OK"}


@v3_data_engineering_router.post("/worker/jobs")
async def de_worker_create_job(body: CreateWorkerJobRequest, request: Request):
    _require_operator_token(request)
    adapter = next((a for a in DATASET_ADAPTERS if a["adapter_id"] == body.adapter_id), None)
    if adapter is None:
        raise HTTPException(status_code=404, detail=f"Unknown adapter_id: {body.adapter_id}")
    if adapter["mode"] == "NO_EXECUTION":
        raise HTTPException(status_code=400, detail="Code security benchmark sources are NO_EXECUTION isolated.")
    job = _job_repo().create_job(
        adapter_id=body.adapter_id,
        processing_scope=body.processing_scope,
        max_rows=body.max_rows,
        idempotency_key=body.idempotency_key,
    )
    return job


@v3_data_engineering_router.post("/worker/jobs/{job_id}/transition")
async def de_worker_transition_job(job_id: str, body: TransitionWorkerJobRequest, request: Request):
    _require_operator_token(request)
    try:
        return _job_repo().transition(job_id, body.target_state.upper(), stage=body.stage)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (InvalidJobTransitionError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@v3_data_engineering_router.get("/semantic/schemas")
async def de_semantic_schemas():
    items = list_semantic_schemas()
    return {"schema_version": "3.1.0", "total": len(items), "items": items}


@v3_data_engineering_router.get("/semantic/overview")
async def de_semantic_overview():
    mf = _load_semantic_manifest()
    items = mf.get("items") or []
    return {
        "phase": mf.get("phase", "9.0E"),
        "schema_version": mf.get("schema_version", "3.1.0"),
        "generated_at": mf.get("generated_at"),
        "datasets_processed": len(items),
        "items": [
            {
                "dataset_id": it.get("dataset_id"),
                "scope": it.get("scope"),
                "outputs": [
                    {"relative_path": o.get("relative_path"), "rows": o.get("rows"), "size_bytes": o.get("size_bytes"), "sha256_prefix": (o.get("sha256") or "")[:12]}
                    for o in (it.get("outputs") or [])
                ],
                "validation_passed": (it.get("validation") or {}).get("passed", False),
                "warnings": (it.get("validation") or {}).get("warnings", []),
                "benchmark": it.get("benchmark"),
            }
            for it in items
        ],
    }


@v3_data_engineering_router.get("/relationships")
async def de_relationships(
    source: str = Query(default="d3fend", pattern="^(d3fend|attack)$"),
    search: str = Query(default="", max_length=80),
    rel_type: str = Query(default="", max_length=64),
    limit: int = Query(default=40, ge=1, le=100),
):
    pq_root = _parquet_root()
    if pq_root is None:
        return {"source": source, "entities_total": 0, "relationships_total": 0, "items": []}
    if source == "d3fend":
        ent_p = pq_root / "security_knowledge" / "mitre_d3fend" / "d3fend_entities.parquet"
        rel_p = pq_root / "security_knowledge" / "mitre_d3fend" / "d3fend_relationships.parquet"
        type_col = "relationship_type"
        s_col, p_col, t_col = "source_entity_id", "predicate", "target_entity_id"
    else:
        ent_p = pq_root / "security_knowledge" / "mitre_attack" / "attack_entities_ics_mobile.parquet"
        rel_p = pq_root / "security_knowledge" / "mitre_attack" / "attack_relationships_ics_mobile.parquet"
        type_col = "relationship_type"
        s_col, p_col, t_col = "source_ref", "relationship_type", "target_ref"

    if not rel_p.exists():
        return {"source": source, "entities_total": 0, "relationships_total": 0, "items": [], "status": "NOT_PROCESSED"}

    import polars as pl

    ent_total = int(pl.scan_parquet(ent_p).select(pl.len()).collect().item()) if ent_p.exists() else 0
    lf = pl.scan_parquet(rel_p)
    rel_total = int(lf.select(pl.len()).collect().item())
    if rel_type.strip():
        lf = lf.filter(pl.col(type_col).str.to_lowercase().str.contains(rel_type.strip().lower(), literal=True))
    if search.strip():
        q = search.strip().lower()
        lf = lf.filter(
            pl.col(s_col).str.to_lowercase().str.contains(q, literal=True)
            | pl.col(t_col).str.to_lowercase().str.contains(q, literal=True)
        )
    df = lf.limit(limit).collect()
    rel_types_df = pl.scan_parquet(rel_p).group_by(type_col).len().sort("len", descending=True).limit(20).collect()
    return {
        "source": source,
        "entities_total": ent_total,
        "relationships_total": rel_total,
        "relationship_types": rel_types_df.to_dicts(),
        "items": df.to_dicts(),
        "bounded_limit": limit,
    }


@v3_data_engineering_router.get("/lineage")
async def de_lineage():
    mf_90e = _load_semantic_manifest()
    mf_90d = load_processed_manifest(_dataset_root())
    try:
        db_lineage = _job_repo().list_lineage(limit=100)
    except HTTPException:
        db_lineage = []
    return {
        "phase9_0d_manifest_items": len(mf_90d.get("items") or []),
        "phase9_0e_manifest_items": len(mf_90e.get("items") or []),
        "worker_lineage_records": db_lineage,
        "semantic_items": [
            {
                "dataset_id": it.get("dataset_id"),
                "scope": it.get("scope"),
                "source_bytes_consumed": (it.get("benchmark") or {}).get("source_bytes_consumed"),
                "outputs": [
                    {"relative_path": o.get("relative_path"), "sha256_prefix": (o.get("sha256") or "")[:12], "rows": o.get("rows"), "size_bytes": o.get("size_bytes")}
                    for o in (it.get("outputs") or [])
                ],
                "validation_passed": (it.get("validation") or {}).get("passed", False),
            }
            for it in (mf_90e.get("items") or [])
        ],
    }


@v3_data_engineering_router.get("/benchmarks/reconciliation")
async def de_benchmarks_reconciliation():
    mf_90d = load_processed_manifest(_dataset_root())
    mf_90e = _load_semantic_manifest()
    return {
        "phase9_0d_reconciliation": reconcile_phase9_0d_ratios(mf_90d.get("items") or []),
        "phase9_0e_benchmarks": [it.get("benchmark") for it in (mf_90e.get("items") or []) if it.get("benchmark")],
    }
