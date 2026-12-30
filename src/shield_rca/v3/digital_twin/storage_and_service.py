"""Isolated SQLite WAL Storage & Interactive Service Facade for Phase 9.17."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

from .adapters_and_graph import DependencyGraph, build_unified_twin_seed
from .config import DEFAULT_UDT_DB_PATH, SCHEMA_VERSION, UDT_RESEARCH_ROOT
from .state_sim_recovery import (
    ALLOWLISTED_SCENARIOS,
    VersionedStateEngine,
    check_prediction_compatibility,
    compare_recovery_options,
    compute_data_quality,
    run_what_if_simulation,
)

UDT_SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS udt_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS udt_entities (entity_id TEXT PRIMARY KEY, domain TEXT NOT NULL, category TEXT NOT NULL, tenant_namespace TEXT NOT NULL, state TEXT NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS udt_relationships (rel_id TEXT PRIMARY KEY, src_id TEXT NOT NULL, dst_id TEXT NOT NULL, rel_type TEXT NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS udt_snapshots (snapshot_id TEXT PRIMARY KEY, version INTEGER NOT NULL, snapshot_hash TEXT NOT NULL, entity_count INTEGER NOT NULL, details_json TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS udt_simulations (simulation_id TEXT PRIMARY KEY, base_snapshot_id TEXT NOT NULL, scenario_id TEXT NOT NULL, critical_preserved INTEGER NOT NULL, details_json TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS udt_experiments (exp_id TEXT PRIMARY KEY, group_name TEXT NOT NULL, evidence_class TEXT NOT NULL, status TEXT NOT NULL, duration_ms REAL NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS udt_audit_events (audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL, actor TEXT NOT NULL, summary TEXT NOT NULL, created_at TEXT NOT NULL);
"""


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class UdtRepository:
    def __init__(self, db_path: Path | None = None) -> None:
        ov = os.getenv("TRINETRA_UDT_DB_PATH", "").strip()
        self.db_path = Path(db_path) if db_path else (Path(ov) if ov else DEFAULT_UDT_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(UDT_SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO udt_meta VALUES ('schema_version',?,?)", (SCHEMA_VERSION, _now_iso()))
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        return con

    def upsert_seed(self, ents: list[dict[str, Any]], rels: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO udt_entities VALUES (?,?,?,?,?,?)", [(e["entity_id"], e["domain"], e["category"], e["tenant_namespace"], e["state"], json.dumps(e)) for e in ents])
            con.executemany("INSERT OR REPLACE INTO udt_relationships VALUES (?,?,?,?,?)", [(r["rel_id"], r["src_id"], r["dst_id"], r["rel_type"], json.dumps(r)) for r in rels])
            con.commit()
        finally:
            con.close()

    def save_snapshot(self, d: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute("INSERT OR REPLACE INTO udt_snapshots VALUES (?,?,?,?,?,?)", (d["snapshot_id"], d["version"], d["snapshot_hash"], d["entity_count"], json.dumps(d), d.get("created_at", time.time())))
            con.commit()
        finally:
            con.close()

    def list_snapshots(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT snapshot_id, version, snapshot_hash, entity_count, created_at FROM udt_snapshots ORDER BY created_at DESC LIMIT 100").fetchall()
            return [{"snapshot_id": r[0], "version": r[1], "snapshot_hash": r[2], "entity_count": r[3], "created_at": r[4]} for r in rows]
        finally:
            con.close()

    def save_simulation(self, d: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute("INSERT OR REPLACE INTO udt_simulations VALUES (?,?,?,?,?,?)", (d["simulation_id"], d["base_snapshot_id"], d["scenario_id"], int(d["critical_services_preserved"]), json.dumps(d), time.time()))
            con.commit()
        finally:
            con.close()

    def list_simulations(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM udt_simulations ORDER BY created_at DESC LIMIT 100").fetchall()]
        finally:
            con.close()

    def save_experiments(self, rows: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO udt_experiments VALUES (?,?,?,?,?,?)", [(r["id"], r["group"], r["evidence_class"], r["status"], float(r.get("duration_ms", 0.0)), json.dumps(r)) for r in rows])
            con.commit()
        finally:
            con.close()

    def list_experiments(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM udt_experiments ORDER BY exp_id").fetchall()]
        finally:
            con.close()

    def log_audit(self, action: str, actor: str, summary: str) -> None:
        con = self._connect()
        try:
            con.execute("INSERT INTO udt_audit_events (action_type, actor, summary, created_at) VALUES (?,?,?,?)", (action, actor, summary, _now_iso()))
            con.commit()
        finally:
            con.close()

    def list_audit(self, limit: int = 150) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT audit_id, action_type, actor, summary, created_at FROM udt_audit_events ORDER BY audit_id DESC LIMIT ?", (limit,)).fetchall()
            return [{"audit_id": r[0], "action_type": r[1], "actor": r[2], "summary": r[3], "created_at": r[4]} for r in rows]
        finally:
            con.close()

    def counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            return {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ("udt_entities", "udt_relationships", "udt_snapshots", "udt_simulations", "udt_experiments", "udt_audit_events")}
        finally:
            con.close()

    def integrity_check(self) -> str:
        con = self._connect()
        try:
            return str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        finally:
            con.close()


class DigitalTwinService:
    def __init__(self, *, db_path: Path | None = None, research_root: Path | None = None) -> None:
        self.db = UdtRepository(db_path=db_path)
        self.research_root = Path(research_root) if research_root else UDT_RESEARCH_ROOT
        self.ents, self.rels = build_unified_twin_seed()
        self.graph = DependencyGraph(self.ents, self.rels)
        self.state_engine = VersionedStateEngine()
        self.db.upsert_seed([e.model_dump() for e in self.ents], [r.model_dump() for r in self.rels])

    def _manifest(self) -> dict[str, Any]:
        p = self.research_root / "manifests" / "phase9_17_results.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def get_overview(self) -> dict[str, Any]:
        m = self._manifest()
        return {
            "phase": "9.17",
            "schema_version": SCHEMA_VERSION,
            "db_integrity": self.db.integrity_check(),
            "db_counts": self.db.counts(),
            "metrics": m.get("metrics", {}),
            "quality": compute_data_quality(self.ents, self.graph),
            "visualization_3d_mode": "CANVAS_3D_PROJECTION_NO_THREEJS_DEP",
            "safety": {
                "SAFE_MODE": True,
                "HOST_DISABLED": True,
                "ACCOUNT_MUTATION_ENABLED": False,
                "OFFENSIVE_ROUTE_DISCOVERY_DISABLED": True,
                "RESEARCH_ONLY": True,
            },
        }

    def get_topology(self) -> dict[str, Any]:
        return {
            "nodes": [e.model_dump() for e in self.ents],
            "edges": [r.model_dump() for r in self.graph.edges],
            "backend_total_nodes": len(self.ents),
            "rendered_subset_nodes": len(self.ents),
            "components": self.graph.connected_components(),
            "cycles_detected": self.graph.detect_cycles(),
        }

    def create_snapshot(self) -> dict[str, Any]:
        snap = self.state_engine.create_snapshot(self.ents, self.rels)
        d = snap.model_dump()
        self.db.save_snapshot(d)
        self.db.log_audit("SNAPSHOT_CREATED", "operator", f"{snap.snapshot_id} ({snap.entity_count} entities)")
        return {"snapshot_id": snap.snapshot_id, "version": snap.version, "snapshot_hash": snap.snapshot_hash, "entity_count": snap.entity_count}

    def run_simulation(self, *, scenario_id: str, target_entity_id: str) -> dict[str, Any]:
        base = self.state_engine.create_snapshot(self.ents, self.rels)
        res = run_what_if_simulation(base, scenario_id, target_entity_id)
        d = res.model_dump()
        self.db.save_simulation(d)
        self.db.log_audit("SIMULATION_RUN", "operator", f"{res.simulation_id} scenario={scenario_id} target={target_entity_id}")
        return d

    def get_scenarios(self) -> list[str]:
        return sorted(ALLOWLISTED_SCENARIOS)

    def get_recovery_options(self) -> list[dict[str, Any]]:
        return compare_recovery_options()

    def get_prediction_overlay(self) -> dict[str, Any]:
        return check_prediction_compatibility("network_state_280d", 280)
