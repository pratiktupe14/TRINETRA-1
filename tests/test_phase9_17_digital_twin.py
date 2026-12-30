"""Focused tests for Phase 9.17 Unified Cybersecurity Digital Twin."""

from __future__ import annotations

from pathlib import Path

from shield_rca.v3.digital_twin import DigitalTwinService
from shield_rca.v3.digital_twin.experiments_dt01_dt60 import run_dt01_to_dt60


def test_dt01_to_dt60_all_pass():
    res = run_dt01_to_dt60()
    m = res["metrics"]
    assert m["total_scenarios"] == 60
    assert m["failed"] == 0, [r for r in res["scenarios"] if r["status"] != "PASS"]
    assert m["passed"] == 60
    assert m["domains_integrated"] == 11
    assert m["host_commands_executed"] == 0
    assert m["packets_generated"] == 0
    assert len(res["benchmarks"]) >= 4


def test_interactive_udt_service_persists_across_restart(tmp_path: Path):
    db = tmp_path / "udt.sqlite"
    s1 = DigitalTwinService(db_path=db, research_root=tmp_path)
    topo = s1.get_topology()
    assert topo["backend_total_nodes"] == 14
    assert topo["cycles_detected"] is False

    snap = s1.create_snapshot()
    assert len(snap["snapshot_hash"]) == 64

    sim = s1.run_simulation(scenario_id="database_unavailable", target_entity_id="db_sqlite_01")
    assert sim["packets_generated"] == 0
    assert sim["critical_services_preserved"] is False

    s2 = DigitalTwinService(db_path=db, research_root=tmp_path)
    assert len(s2.db.list_snapshots()) == 1
    assert len(s2.db.list_simulations()) == 1
    assert s2.db.integrity_check() == "ok"
