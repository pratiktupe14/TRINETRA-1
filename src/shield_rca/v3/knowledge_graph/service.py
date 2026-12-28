"""Unified read-only exploration facade for Phase 9.2 Knowledge Graph."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from shield_rca.v3.knowledge_graph.repository import KnowledgeGraphRepository


class KnowledgeGraphService:
    def __init__(self, db_path: Path | None):
        self.repo = KnowledgeGraphRepository(db_path) if db_path else None

    def get_overview(self) -> dict[str, Any]:
        if not self.repo:
            return {"status": "UNCONFIGURED", "active_snapshot": None}
        st = self.repo.get_stats()
        st["validation"] = self.repo.get_validation()
        return st

    def search_entities(self, *, search: str = "", entity_type: str = "", domain: str = "", limit: int = 40) -> dict[str, Any]:
        items = self.repo.search_entities(search=search, entity_type=entity_type, domain=domain, limit=limit) if self.repo else []
        return {"items": items, "total_returned": len(items), "bounded_limit": max(1, min(limit, 100))}

    def get_neighborhood(self, entity_id: str, *, max_depth: int = 1, max_nodes: int = 40, max_edges: int = 60) -> dict[str, Any]:
        if not self.repo:
            return {"nodes": [], "edges": [], "truncated": False}
        return self.repo.get_neighborhood(entity_id, max_depth=max_depth, max_nodes=max_nodes, max_edges=max_edges)
