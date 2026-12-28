"""Indexed SQLite Knowledge Graph repository with atomic snapshots & bounded queries.

Strictly refuses protected artifacts (cyberheal.db). Closes all SQLite handles explicitly.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any

from shield_rca.v2.protected_guard import is_protected_artifact_path
from shield_rca.v3.core.exceptions import V3ProtectedPathError

_DDL = """
CREATE TABLE IF NOT EXISTS kg_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 0,
    entity_count INTEGER NOT NULL DEFAULT 0,
    relationship_count INTEGER NOT NULL DEFAULT 0,
    notes TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS kg_entities (
    entity_id TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    source_namespace TEXT NOT NULL,
    source_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    description TEXT,
    source_version TEXT,
    domain TEXT,
    validity_state TEXT NOT NULL DEFAULT 'ACTIVE',
    provenance_ref TEXT,
    PRIMARY KEY (snapshot_id, entity_id)
);
CREATE INDEX IF NOT EXISTS idx_kg_ent_type ON kg_entities(snapshot_id, entity_type);
CREATE INDEX IF NOT EXISTS idx_kg_ent_src ON kg_entities(snapshot_id, source_id);
CREATE INDEX IF NOT EXISTS idx_kg_ent_name ON kg_entities(snapshot_id, display_name);

CREATE TABLE IF NOT EXISTS kg_relationships (
    relationship_id TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    source_entity_id TEXT NOT NULL,
    target_entity_id TEXT NOT NULL,
    relationship_type TEXT NOT NULL,
    original_predicate TEXT,
    source_identifier TEXT NOT NULL,
    derivation_method TEXT NOT NULL,
    validity_state TEXT NOT NULL DEFAULT 'ACTIVE',
    evidence_ref TEXT,
    PRIMARY KEY (snapshot_id, relationship_id)
);
CREATE INDEX IF NOT EXISTS idx_kg_rel_src ON kg_relationships(snapshot_id, source_entity_id);
CREATE INDEX IF NOT EXISTS idx_kg_rel_tgt ON kg_relationships(snapshot_id, target_entity_id);
CREATE INDEX IF NOT EXISTS idx_kg_rel_type ON kg_relationships(snapshot_id, relationship_type);

CREATE TABLE IF NOT EXISTS kg_validation (
    snapshot_id TEXT PRIMARY KEY,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class KnowledgeGraphRepository:
    def __init__(self, db_path: Path):
        resolved = Path(db_path).resolve()
        if is_protected_artifact_path(resolved):
            raise V3ProtectedPathError("Refusing to write knowledge graph DB to protected artifact.")
        self.db_path = resolved

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(str(self.db_path), timeout=20.0)
        try:
            con.executescript(_DDL)
            con.commit()
        finally:
            con.close()

    def _rw(self) -> sqlite3.Connection:
        self.initialize()
        con = sqlite3.connect(str(self.db_path), timeout=20.0)
        con.row_factory = sqlite3.Row
        return con

    def _ro(self) -> sqlite3.Connection | None:
        if not self.db_path.exists():
            return None
        con = sqlite3.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        return con

    def begin_snapshot(self, *, notes: str = "") -> str:
        sid = f"kgs_{uuid.uuid4().hex[:10]}"
        con = self._rw()
        try:
            con.execute(
                "INSERT INTO kg_snapshots (snapshot_id, status, is_active, notes, created_at) VALUES (?, 'STAGING', 0, ?, ?)",
                (sid, notes, _utc()),
            )
            con.commit()
            return sid
        finally:
            con.close()

    def bulk_insert_entities(self, snapshot_id: str, entities: list[dict[str, Any]]) -> int:
        if not entities:
            return 0
        con = self._rw()
        try:
            con.execute("BEGIN")
            con.executemany(
                """INSERT OR IGNORE INTO kg_entities
                   (entity_id, snapshot_id, entity_type, source_namespace, source_id, display_name,
                    description, source_version, domain, validity_state, provenance_ref)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    (
                        e["entity_id"], snapshot_id, e["entity_type"], e["source_namespace"],
                        e["source_id"], e["display_name"][:240], (e.get("description") or "")[:400] or None,
                        e.get("source_version"), e.get("domain"), e.get("validity_state", "ACTIVE"),
                        e.get("provenance_ref"),
                    )
                    for e in entities
                ],
            )
            con.commit()
            return len(entities)
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def bulk_insert_relationships(self, snapshot_id: str, rels: list[dict[str, Any]]) -> int:
        if not rels:
            return 0
        con = self._rw()
        try:
            con.execute("BEGIN")
            con.executemany(
                """INSERT OR IGNORE INTO kg_relationships
                   (relationship_id, snapshot_id, source_entity_id, target_entity_id, relationship_type,
                    original_predicate, source_identifier, derivation_method, validity_state, evidence_ref)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    (
                        r["relationship_id"], snapshot_id, r["source_entity_id"], r["target_entity_id"],
                        r["relationship_type"], r.get("original_predicate"), r["source_identifier"],
                        r["derivation_method"], r.get("validity_state", "ACTIVE"), r.get("evidence_ref"),
                    )
                    for r in rels
                ],
            )
            con.commit()
            return len(rels)
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def publish_snapshot(self, snapshot_id: str, validation_report: dict[str, Any]) -> dict[str, Any]:
        con = self._rw()
        try:
            con.execute("BEGIN IMMEDIATE")
            ec = int(con.execute("SELECT COUNT(*) FROM kg_entities WHERE snapshot_id = ?", (snapshot_id,)).fetchone()[0])
            rc = int(con.execute("SELECT COUNT(*) FROM kg_relationships WHERE snapshot_id = ?", (snapshot_id,)).fetchone()[0])
            con.execute("INSERT OR REPLACE INTO kg_validation (snapshot_id, report_json, created_at) VALUES (?, ?, ?)", (snapshot_id, json.dumps(validation_report), _utc()))
            con.execute("UPDATE kg_snapshots SET is_active = 0 WHERE is_active = 1")
            con.execute("UPDATE kg_snapshots SET status = 'ACTIVE', is_active = 1, entity_count = ?, relationship_count = ? WHERE snapshot_id = ?", (ec, rc, snapshot_id))
            con.commit()
            return {"snapshot_id": snapshot_id, "status": "ACTIVE", "entity_count": ec, "relationship_count": rc}
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def fail_snapshot(self, snapshot_id: str, *, reason: str) -> None:
        con = self._rw()
        try:
            con.execute("UPDATE kg_snapshots SET status = 'FAILED', is_active = 0, notes = ? WHERE snapshot_id = ?", (reason[:300], snapshot_id))
            con.commit()
        finally:
            con.close()

    def get_active_snapshot(self) -> dict[str, Any] | None:
        con = self._ro()
        if not con:
            return None
        try:
            row = con.execute("SELECT * FROM kg_snapshots WHERE is_active = 1 ORDER BY created_at DESC LIMIT 1").fetchone()
            return dict(row) if row else None
        finally:
            con.close()

    def list_snapshots(self, limit: int = 20) -> list[dict[str, Any]]:
        con = self._ro()
        if not con:
            return []
        try:
            return [dict(r) for r in con.execute("SELECT * FROM kg_snapshots ORDER BY created_at DESC LIMIT ?", (max(1, min(limit, 50)),)).fetchall()]
        finally:
            con.close()

    def get_validation(self, snapshot_id: str | None = None) -> dict[str, Any] | None:
        snap = self.get_active_snapshot() if snapshot_id is None else {"snapshot_id": snapshot_id}
        if not snap:
            return None
        con = self._ro()
        if not con:
            return None
        try:
            row = con.execute("SELECT report_json FROM kg_validation WHERE snapshot_id = ?", (snap["snapshot_id"],)).fetchone()
            return json.loads(row["report_json"]) if row else None
        finally:
            con.close()

    def search_entities(self, *, search: str = "", entity_type: str = "", domain: str = "", limit: int = 40) -> list[dict[str, Any]]:
        snap = self.get_active_snapshot()
        if not snap:
            return []
        con = self._ro()
        if not con:
            return []
        try:
            clauses = ["snapshot_id = ?"]
            params: list[Any] = [snap["snapshot_id"]]
            if entity_type.strip():
                clauses.append("entity_type = ?")
                params.append(entity_type.strip().upper())
            if domain.strip():
                clauses.append("domain = ?")
                params.append(domain.strip().upper())
            if search.strip():
                q = f"%{search.strip()}%"
                clauses.append("(display_name LIKE ? OR source_id LIKE ? OR entity_id LIKE ?)")
                params.extend([q, q, q])
            params.append(max(1, min(limit, 100)))
            rows = con.execute(f"SELECT * FROM kg_entities WHERE {' AND '.join(clauses)} LIMIT ?", params).fetchall()
            return [dict(r) for r in rows]
        finally:
            con.close()

    def get_entity(self, entity_id: str) -> dict[str, Any] | None:
        snap = self.get_active_snapshot()
        if not snap:
            return None
        con = self._ro()
        if not con:
            return None
        try:
            row = con.execute("SELECT * FROM kg_entities WHERE snapshot_id = ? AND entity_id = ?", (snap["snapshot_id"], entity_id)).fetchone()
            return dict(row) if row else None
        finally:
            con.close()

    def get_neighborhood(self, entity_id: str, *, max_depth: int = 1, max_nodes: int = 40, max_edges: int = 60) -> dict[str, Any]:
        """Strictly bounded BFS neighborhood exploration (depth<=2, nodes<=80, edges<=120)."""
        snap = self.get_active_snapshot()
        if not snap:
            return {"nodes": [], "edges": [], "truncated": False}
        sid = snap["snapshot_id"]
        depth_cap = max(1, min(max_depth, 2))
        node_cap = max(1, min(max_nodes, 80))
        edge_cap = max(1, min(max_edges, 120))

        con = self._ro()
        if not con:
            return {"nodes": [], "edges": [], "truncated": False}
        try:
            visited = {entity_id}
            frontier = {entity_id}
            edges: list[dict[str, Any]] = []
            edge_ids: set[str] = set()
            truncated = False

            for _ in range(depth_cap):
                if not frontier or len(edges) >= edge_cap:
                    break
                next_frontier: set[str] = set()
                for cur in sorted(frontier):
                    if len(edges) >= edge_cap:
                        truncated = True
                        break
                    rows = con.execute(
                        "SELECT * FROM kg_relationships WHERE snapshot_id = ? AND (source_entity_id = ? OR target_entity_id = ?) LIMIT ?",
                        (sid, cur, cur, edge_cap - len(edges)),
                    ).fetchall()
                    for r in rows:
                        rd = dict(r)
                        if rd["relationship_id"] in edge_ids:
                            continue
                        edge_ids.add(rd["relationship_id"])
                        edges.append(rd)
                        for nbr in (rd["source_entity_id"], rd["target_entity_id"]):
                            if nbr not in visited:
                                if len(visited) >= node_cap:
                                    truncated = True
                                else:
                                    visited.add(nbr)
                                    next_frontier.add(nbr)
                frontier = next_frontier

            placeholders = ",".join("?" for _ in visited)
            nodes = [
                dict(r)
                for r in con.execute(
                    f"SELECT * FROM kg_entities WHERE snapshot_id = ? AND entity_id IN ({placeholders})",
                    [sid, *visited],
                ).fetchall()
            ]
            return {"snapshot_id": sid, "root_id": entity_id, "nodes": nodes, "edges": edges, "truncated": truncated}
        finally:
            con.close()

    def get_stats(self) -> dict[str, Any]:
        snap = self.get_active_snapshot()
        if not snap:
            return {"active_snapshot": None, "entities_by_type": [], "relationships_by_type": []}
        con = self._ro()
        if not con:
            return {"active_snapshot": snap, "entities_by_type": [], "relationships_by_type": []}
        try:
            sid = snap["snapshot_id"]
            ebt = [dict(r) for r in con.execute("SELECT entity_type, COUNT(*) AS count FROM kg_entities WHERE snapshot_id = ? GROUP BY entity_type ORDER BY count DESC", (sid,)).fetchall()]
            rbt = [dict(r) for r in con.execute("SELECT relationship_type, COUNT(*) AS count FROM kg_relationships WHERE snapshot_id = ? GROUP BY relationship_type ORDER BY count DESC", (sid,)).fetchall()]
            return {"active_snapshot": snap, "entities_by_type": ebt, "relationships_by_type": rbt}
        finally:
            con.close()
