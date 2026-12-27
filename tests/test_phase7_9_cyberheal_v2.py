"""Phase 7.9 Automated Test Suite — Unified Governed CyberHeal v2 Orchestration."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "configs") not in sys.path:
    sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v2.cyberheal_v2 import (
    AutonomyLevel,
    CyberHealV2Orchestrator,
    CyberHealV2Store,
    ExecutionOutcomeState,
    ResponsePlanStep,
    export_response_plan_schema,
    export_unified_incident_schema,
    get_defensive_capability_registry,
    validate_plan_dag,
)


def test_schemas_capabilities_and_dag_cycle_detection(tmp_path: Path) -> None:
    s1 = export_unified_incident_schema(tmp_path / "inc.json")
    s2 = export_response_plan_schema(tmp_path / "plan.json")
    assert s1["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert s2["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert len(get_defensive_capability_registry()) == 10

    ok_steps = [
        ResponsePlanStep(step_id="S1", capability_id="backup_integrity_verify", target_id="F1"),
        ResponsePlanStep(step_id="S2", capability_id="fixture_data_restore", target_id="F1", depends_on=["S1"]),
    ]
    assert validate_plan_dag(ok_steps)[0] is True

    cyc_steps = [
        ResponsePlanStep(step_id="A", capability_id="app_fixture_recovery", target_id="F1", depends_on=["B"]),
        ResponsePlanStep(step_id="B", capability_id="endpoint_fixture_containment", target_id="F1", depends_on=["A"]),
    ]
    assert validate_plan_dag(cyc_steps)[0] is False


def test_all_14_integrated_scenarios_level4_and_restart_recovery(tmp_path: Path) -> None:
    db_path = tmp_path / "chv2.db"
    orch = CyberHealV2Orchestrator(store=CyberHealV2Store(db_path))
    summary = orch.run_all_scenarios_a_to_n()
    assert summary["total"] == 14
    assert summary["matched"] == 14
    assert summary["m_idempotent_dedup"] is True

    # Level 4 must remain strictly disabled/blocked
    l4 = orch.run_workflow(
        scenario_id="SCEN_L4",
        idempotency_key="l4-test",
        autonomy_level=AutonomyLevel.LEVEL_4_PRODUCTION_AUTONOMOUS_DISABLED,
    )
    assert l4["workflow"]["final_state"] == ExecutionOutcomeState.BLOCKED.value
    assert l4["workflow"]["host_modified"] is False

    # Simulated restart: new orchestrator over same SQLite DB deduplicates prior idempotency key
    orch2 = CyberHealV2Orchestrator(store=CyberHealV2Store(db_path))
    replay = orch2.run_workflow(scenario_id="SCEN_N", idempotency_key="lab-SCEN_N")
    assert replay["deduplicated"] is True
    assert orch2.store.integrity_check() == "ok"


def test_api_routes_auth_and_overview(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TRINETRA_CYBERHEAL_V2_DB_PATH", str(tmp_path / "api_chv2.db"))
    import shield_rca.v2.cyberheal_v2.orchestrator as om
    om._singleton_chv2 = None

    from api.main import app
    client = TestClient(app)

    ov = client.get("/api/v1/cyberheal-v2/overview")
    assert ov.status_code == 200
    body = ov.json()
    assert body["safe_mode"] is True
    assert body["level_4_production_status"] == "DESIGN_ONLY_DISABLED"
    assert body["physical_host_autonomous_enabled"] is False

    for path, payload in (
        ("/api/v1/cyberheal-v2/emergency-stop", {"active": True}),
        ("/api/v1/cyberheal-v2/workflows/run", {"scenario_id": "SCEN_A", "idempotency_key": "k"}),
        ("/api/v1/cyberheal-v2/incidents", {"category": "TEST"}),
    ):
        resp = client.post(path, json=payload)
        assert resp.status_code == 401, f"Expected 401 for unauthenticated POST {path}, got {resp.status_code}"


def test_all_nine_protected_artifacts_match_manifest() -> None:
    manifest = json.loads((ROOT / "docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json").read_text(encoding="utf-8"))
    entries = manifest["protected_artifacts"]
    assert len(entries) == 9
    for rel, meta in entries.items():
        actual = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        assert actual == meta["sha256"], f"Protected artifact mismatch: {rel}"
