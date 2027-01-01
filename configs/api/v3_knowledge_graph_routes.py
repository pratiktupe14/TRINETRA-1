"""Versioned FastAPI router for TRINETRA v3.0 Phase 9.2 Security Knowledge Graph.

Namespace: /api/v3/knowledge-graph
- Strictly bounded traversal (depth<=2, nodes<=80, edges<=120).
- ZERO arbitrary SQL or graph query language.
- Mutating rebuild enforces mandatory local operator token (HTTP 401).
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request

from api.security import verify_sensitive_operator_token
from shield_rca.v3.knowledge_graph.builder import build_knowledge_graph_snapshot
from shield_rca.v3.knowledge_graph.repository import KnowledgeGraphRepository
from shield_rca.v3.knowledge_graph.service import KnowledgeGraphService

v3_knowledge_graph_router = APIRouter(
    prefix="/api/v3/knowledge-graph",
    tags=["V3 Security Knowledge Graph"],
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


def _kg_db_path() -> Path | None:
    ov = os.getenv("TRINETRA_KG_DB_PATH", "").strip()
    if ov:
        return Path(ov)
    dr = _dataset_root()
    return (dr / "12_processed" / "knowledge_graph" / "trinetra_kg_v3.sqlite") if dr else None


def _svc() -> KnowledgeGraphService:
    return KnowledgeGraphService(_kg_db_path())


@v3_knowledge_graph_router.get("/overview")
async def kg_overview():
    return _svc().get_overview()


@v3_knowledge_graph_router.get("/entities")
async def kg_entities(
    search: str = Query(default="", max_length=80),
    entity_type: str = Query(default="", max_length=40),
    domain: str = Query(default="", max_length=32),
    limit: int = Query(default=40, ge=1, le=100),
):
    return _svc().search_entities(search=search, entity_type=entity_type, domain=domain, limit=limit)


@v3_knowledge_graph_router.get("/entity/{entity_id:path}")
async def kg_entity_detail(entity_id: str):
    if len(entity_id) > 256:
        raise HTTPException(status_code=400, detail="Entity ID too long.")
    svc = _svc()
    ent = svc.repo.get_entity(entity_id) if svc.repo else None
    if not ent:
        raise HTTPException(status_code=404, detail="Entity not found in active graph snapshot.")
    return ent


@v3_knowledge_graph_router.get("/neighborhood/{entity_id:path}")
async def kg_neighborhood(
    entity_id: str,
    max_depth: int = Query(default=1, ge=1, le=2),
    max_nodes: int = Query(default=30, ge=1, le=80),
    max_edges: int = Query(default=40, ge=1, le=120),
):
    if len(entity_id) > 256:
        raise HTTPException(status_code=400, detail="Entity ID too long.")
    return _svc().get_neighborhood(entity_id, max_depth=max_depth, max_nodes=max_nodes, max_edges=max_edges)


@v3_knowledge_graph_router.get("/snapshots")
async def kg_snapshots():
    svc = _svc()
    return {"items": svc.repo.list_snapshots() if svc.repo else []}


@v3_knowledge_graph_router.get("/validation")
async def kg_validation():
    svc = _svc()
    return {"validation": svc.repo.get_validation() if svc.repo else None}


@v3_knowledge_graph_router.post("/rebuild")
async def kg_rebuild(request: Request):
    _require_operator_token(request)
    dr = _dataset_root()
    dbp = _kg_db_path()
    if not dr or not dbp:
        raise HTTPException(status_code=503, detail="Dataset root or graph DB path unavailable.")
    repo = KnowledgeGraphRepository(dbp)
    return build_knowledge_graph_snapshot(dr, repo, notes="Operator-triggered graph rebuild")
