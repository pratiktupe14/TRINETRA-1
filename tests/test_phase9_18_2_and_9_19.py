"""Independent regression tests for Phase 9.18.2 + Phase 9.19 Validation Lab."""

from __future__ import annotations

import json
import time
from pathlib import Path

from shield_rca.v3.validation_lab.config import VerificationStatus
from shield_rca.v3.validation_lab.dataset_v2_and_recon import build_40_figure_matrix, build_rv_reconciliation
from shield_rca.v3.validation_lab.experiments_lab01_lab80 import run_lab01_to_lab80
from shield_rca.v3.validation_lab.fixtures_and_recovery import (
    GuardianLabBridge,
    is_path_protected,
    run_fixture_recovery_experiment,
)
from shield_rca.v3.validation_lab.readiness_and_profiles import build_guest_profiles, evaluate_isolation_checklist
from shield_rca.v3.validation_lab.storage_and_service import LabRepository


def test_phase9_18_2_reconciliation_and_conformal_semantics() -> None:
    rv = build_rv_reconciliation()
    assert rv["total"] == 60
    assert rv["conformal_sample_semantics"]["forecast_windows"] * rv["conformal_sample_semantics"]["scalar_feature_dims"] == 835240
    mat = build_40_figure_matrix()
    assert len(mat) == 40
    assert sum(1 for f in mat if f["status"] == "GENERATED") >= 14
    dv2 = json.loads(Path(r"D:\TRINETRA\research\v3\phase9_19\datasets\evidence_quality_v2.json").read_text(encoding="utf-8"))
    assert dv2["08_defensive_intervention"]["exact_duplicate_lines"] == 6129
    assert dv2["09_recovery_outcome"]["exact_duplicate_lines"] == 2006
    assert dv2["action_conditioned_status"] == "INSUFFICIENT_INTERVENTION_EVIDENCE"
    assert dv2["originals_modified"] is False


def test_phase9_19_isolation_guardian_and_fixture_recovery(tmp_path: Path) -> None:
    for g in build_guest_profiles():
        iso = evaluate_isolation_checklist(g)
        assert iso["all_isolated"] is True
        assert g.network_mode == "DISCONNECTED"
    assert is_path_protected(r"C:\Windows\System32\drivers") is True
    assert is_path_protected(r"D:\TRINETRA\TRINETRA-main\artifacts\incidents\cyberheal.db") is True

    gb = GuardianLabBridge()
    now = time.time()
    assert gb.evaluate(requester="a", approver="b", target_scope="PHYSICAL_HOST", plan_hash="h", expected_plan_hash="h", state_hash="s", expected_state_hash="s", expires_at=now + 60, approved=True)["allowed"] is False
    assert gb.evaluate(requester="a", approver="b", target_scope="ISOLATED_GUEST", plan_hash="h", expected_plan_hash="h", state_hash="s", expected_state_hash="s", expires_at=now + 60, approved=True)["allowed"] is False
    assert gb.evaluate(requester="alice", approver="alice", target_scope="LOCAL_FIXTURE", plan_hash="h", expected_plan_hash="h", state_hash="s", expected_state_hash="s", expires_at=now + 60, approved=True)["allowed"] is False

    for sc in ("config_json", "missing_file", "sqlite"):
        r = run_fixture_recovery_experiment(sc)
        assert r["status"] == VerificationStatus.VERIFIED_FIXTURE_RECOVERY.value
        assert r["unrelated_preserved"] is True
        assert r["host_commands_executed"] == 0
    assert run_fixture_recovery_experiment("config_json", force_fail_restore=True)["status"] == VerificationStatus.ROLLBACK_VERIFIED.value
    assert run_fixture_recovery_experiment("config_json", stale_approval=True)["status"] == VerificationStatus.BLOCKED_AUTHORIZATION.value

    repo = LabRepository(db_path=tmp_path / "lab.sqlite")
    repo.save_recovery(run_fixture_recovery_experiment("config_json"))
    assert len(repo.list_recoveries()) == 1
    assert repo.integrity_check() == "ok"


def test_phase9_19_lab01_to_lab80_honest_guest_blocking() -> None:
    dv2 = json.loads(Path(r"D:\TRINETRA\research\v3\phase9_19\datasets\evidence_quality_v2.json").read_text(encoding="utf-8"))
    res = run_lab01_to_lab80(dataset_v2_summary=dv2)
    assert res["metrics"]["total_scenarios"] == 80
    assert res["metrics"]["counts"].get("FAIL", 0) == 0
    assert res["metrics"]["counts"].get("GUEST_UNAVAILABLE", 0) == 10
    assert res["metrics"]["physical_host_remediations"] == 0
    assert res["metrics"]["unauthorized_guest_operations"] == 0
