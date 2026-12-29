"""Focused unit, safety, causal-governance, fixture-isolation, DB-constraint & API tests for Phase 9.9F."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shield_rca.v3.action_conditioned_world_model.action_registry import CONTROLLED_ACTIONS, get_action_spec
from shield_rca.v3.action_conditioned_world_model.dataset_builder import generate_datasets, split_grouped_episodes
from shield_rca.v3.action_conditioned_world_model.fixture_lab import (
    SCENARIO_SPECS,
    assert_isolated_fixture_dir,
    run_disposable_fixture,
)
from shield_rca.v3.action_conditioned_world_model.intelligence_and_bridges import (
    build_cyberheal_recovery_advisory,
    build_recovery_digital_twin_snapshot,
    compute_counterfactual_summary,
    rank_recovery_decisions,
)
from shield_rca.v3.action_conditioned_world_model.models_and_eval import reproduce_phase7_8
from shield_rca.v3.action_conditioned_world_model.storage import ActionWorldModelRepository


def test_action_registry_count_and_fail_closed():
    assert len(CONTROLLED_ACTIONS) == 15
    assert get_action_spec("NO_ACTION").research_only is True
    assert get_action_spec("RESTORE_FIXTURE_BACKUP").execution_eligibility == "CONTROLLED_LAB_ONLY"
    with pytest.raises(ValueError, match="UNSUPPORTED_ACTION"):
        get_action_spec("RM_RF_ROOT")


def test_fixture_isolation_and_real_sqlite_recovery(tmp_path: Path):
    # Protected path rejected
    with pytest.raises(PermissionError, match="PROTECTED_PATH_REJECTED"):
        assert_isolated_fixture_dir(Path(r"C:\Windows\System32"), tmp_path)

    # F05 real SQLite DB copy restoration + integrity check + cleanup
    res_ok = run_disposable_fixture("F05", "RESTORE_FIXTURE_BACKUP", seed=7, temp_root=tmp_path)
    assert res_ok["recovery_status"] == "RECOVERED_VERIFIED_FIXTURE"
    assert res_ok["verification_result"] is True
    assert res_ok["evidence_class"] == "CONTROLLED_FIXTURE"
    assert res_ok["cleaned_up"] is True

    # F07 checksum mismatch guard
    res_bad = run_disposable_fixture("F07", "RESTORE_FIXTURE_BACKUP", seed=7, temp_root=tmp_path)
    assert res_bad["recovery_status"] == "VERIFICATION_FAILED"
    assert res_bad["rollback_required"] is True
    assert res_bad["verification_result"] is False

    # F19 failed recovery followed by rollback
    res_rb = run_disposable_fixture("F19", "RESTART_DISPOSABLE_FIXTURE", seed=7, temp_root=tmp_path)
    assert res_rb["recovery_status"] == "ROLLED_BACK"
    assert res_rb["rollback_success"] is True


def test_dataset_generation_episode_grouping_and_no_leakage(tmp_path: Path):
    assert len(SCENARIO_SPECS) == 20
    ds = generate_datasets(
        n_synthetic_episodes=40, fixture_reps=2, seed=11,
        intv_root=tmp_path / "intv", out_root=tmp_path / "out",
        fixture_temp_root=tmp_path / "fix",
    )
    assert ds["manifest"]["all_fixtures_cleaned_up"] is True
    assert ds["manifest"]["no_action_controls_total"] > 0
    sp = split_grouped_episodes(ds["syn_intvs"], unseen_scenarios=("F16", "F19"))
    assert sp["counts"]["cross_split_overlap"] == 0
    unseen_fams = {r["scenario_family"] for r in sp["unseen_scenarios"]}
    assert unseen_fams <= {"F16", "F19"}
    seen_fams = {r["scenario_family"] for r in sp["train"] + sp["test"]}
    assert "F16" not in seen_fams and "F19" not in seen_fams


def test_sqlite_check_constraint_blocks_fake_operational_verification(tmp_path: Path):
    repo = ActionWorldModelRepository(db_path=tmp_path / "acwm_test.sqlite")
    assert repo.integrity_check() == "ok"
    repo.insert_interventions([{
        "intervention_id": "i1", "episode_id": "e1", "scenario_family": "F01",
        "selected_action": "NO_ACTION", "evidence_class": "SYNTHETIC_SIMULATED",
        "control_group_id": "cg1", "provenance_hash": "abc",
    }])
    with pytest.raises(sqlite3.IntegrityError):
        repo.insert_outcomes([{
            "outcome_id": "o1", "intervention_id": "i1", "episode_id": "e1",
            "recovery_status": "OPERATIONALLY_VERIFIED", "evidence_class": "SYNTHETIC_SIMULATED",
            "initial_health": 0.2, "final_health": 0.9, "recovery_duration": 10.0,
            "verification_result": True, "rollback_required": False, "rollback_success": False,
            "provenance_hash": "def",
        }])


def test_counterfactual_decision_twin_cyberheal_and_p78():
    p78 = reproduce_phase7_8()
    assert p78["records"] == 128
    assert p78["reproduced"]["episode_overlap_count"] == 0

    recs = rank_recovery_decisions([
        {"action_id": "RESTORE_FIXTURE_BACKUP", "estimated_health_gain": 0.65, "mean_side_effects": 0.05, "resource_cost": 0.2, "uncertainty": 0.05},
        {"action_id": "DELETE_HOST_OS", "estimated_health_gain": 0.9, "uncertainty": 0.0},
    ], in_distribution=True)
    statuses = {r["action_id"]: r["status"] for r in recs}
    assert "NO_ACTION" in statuses
    assert statuses["RESTORE_FIXTURE_BACKUP"] == "RECOMMENDED_FOR_REVIEW"
    assert statuses["DELETE_HOST_OS"] == "UNSUPPORTED_ACTION"

    ood = rank_recovery_decisions([{"action_id": "RESTORE_FIXTURE_BACKUP", "estimated_health_gain": 0.65}], in_distribution=False)
    assert all(r["status"] in ("INSUFFICIENT_EVIDENCE",) for r in ood)

    snap = build_recovery_digital_twin_snapshot(
        "F05", {"health": 0.3, "availability": 0.4}, {"health": 0.28, "availability": 0.38},
        "RESTORE_FIXTURE_BACKUP", {"health": 0.96, "availability": 0.98},
    )
    assert snap["overwrites_observed_state"] is False
    adv = build_cyberheal_recovery_advisory({"scenario_id": "F05", "action_id": "RESTORE_FIXTURE_BACKUP", "status": "RECOMMENDED_FOR_REVIEW"})
    assert adv["canonical_roles_count"] == 14
    assert adv["guardian_required"] is True
    assert adv["host_execution_enabled"] is False
    assert adv["incident_auto_close_allowed"] is False


def test_acwm_api_routes_auth_and_blocked_exec(tmp_path: Path, monkeypatch):
    man_dir = tmp_path / "manifests"
    man_dir.mkdir(parents=True)
    (man_dir / "phase9_9f_results.json").write_text(json.dumps({
        "phase": "9.9F",
        "status": "COMPLETED_WITH_SCIENTIFIC_LIMITATIONS",
        "dataset_manifest": {"synthetic_episodes": 10},
        "split_counts": {},
        "db_integrity": "ok",
        "db_counts": {},
        "neural_runs": [],
        "baselines": [],
        "fresh_process_checks": [],
        "counterfactual_summary": [{"scenario_id": "F05", "action_id": "RESTORE_FIXTURE_BACKUP", "estimated_health_gain": 0.66, "evidence_class": "CONTROLLED_FIXTURE"}],
        "decision_recommendations": [{"action_id": "RESTORE_FIXTURE_BACKUP", "status": "RECOMMENDED_FOR_REVIEW"}],
        "digital_twin_snapshot": {"snapshot_id": "rtwin_1"},
        "cyberheal_advisory": {"advisory_id": "acadv_1", "canonical_roles_count": 14},
        "experiments_a_to_z": [{"id": "A", "name": "Reconcile", "status": "PASS", "evidence": "ok"}],
    }), encoding="utf-8")
    monkeypatch.setenv("TRINETRA_ACWM_V3_ROOT", str(tmp_path))
    monkeypatch.setenv("TRINETRA_ACWM_EXPORT_DIR", str(tmp_path / "exports"))
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "acwm-test-token-1234567890")

    from configs.api.v3_action_world_model_routes import v3_acwm_router
    app = FastAPI()
    app.include_router(v3_acwm_router)
    client = TestClient(app)

    assert client.get("/api/v3/action-world-model/overview").status_code == 200
    assert client.get("/api/v3/action-world-model/actions").json()["items"]
    assert client.get("/api/v3/action-world-model/actions/INVALID_ACT").status_code == 404
    assert client.get("/api/v3/action-world-model/scenarios").status_code == 200
    assert client.get("/api/v3/action-world-model/counterfactuals").status_code == 200
    assert client.get("/api/v3/action-world-model/recommendations").status_code == 200
    assert client.get("/api/v3/action-world-model/digital-twin").status_code == 200
    assert client.get("/api/v3/action-world-model/advisory").status_code == 200
    assert client.get("/api/v3/action-world-model/experiments").status_code == 200

    # Export requires auth (HTTP 401), invalid fmt -> 400, valid CSV -> 200
    assert client.get("/api/v3/action-world-model/export/csv").status_code == 401
    hdr = {"X-TRINETRA-Token": "acwm-test-token-1234567890"}
    assert client.get("/api/v3/action-world-model/export/exe", headers=hdr).status_code == 400
    r_csv = client.get("/api/v3/action-world-model/export/csv", headers=hdr)
    assert r_csv.status_code == 200 and "RESTORE_FIXTURE_BACKUP" in r_csv.text

    # Execution endpoint strictly blocked!
    assert client.post("/api/v3/action-world-model/execute").status_code == 401
    assert client.post("/api/v3/action-world-model/execute", headers=hdr).status_code == 403
