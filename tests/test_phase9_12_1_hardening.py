"""Focused tests for Phase 9.12.1 AR01-AR40 reconciliation & interactive recovery."""

from __future__ import annotations

from pathlib import Path

import pytest

from shield_rca.v3.application_recovery.hardening import (
    InteractiveAppRecoveryStore,
    build_runtime_provisioning_guide,
    reconcile_ar01_ar40,
)


def test_phase9_12_1_ar01_ar40_reconciliation():
    rec = reconcile_ar01_ar40()
    assert rec["total_scenarios"] == 40
    assert rec["mutually_exclusive_sum"] == 40
    de = rec["denominator_explanation"]
    assert de["measured_fixture_rows_total"] == 18
    assert de["verified_recoveries_in_measured_fixture"] == 14
    assert de["correct_config_rejections_in_measured_fixture"] == 4
    assert de["correct_config_rejection_ids"] == ["AR27", "AR28", "AR29", "AR30"]
    assert de["overall_recovery_rate_reported"] is False
    assert len(build_runtime_provisioning_guide()) >= 12


def test_phase9_12_1_interactive_lifecycle_persists(tmp_path: Path):
    db = tmp_path / "ar_int.sqlite"
    store = InteractiveAppRecoveryStore(db_path=db)
    fix = store.register_fixture(app_name="DemoPy", runtime_type="Python")
    plan = store.create_plan(fixture_id=fix["fixture_id"])
    plan = store.request_guardian_review(plan["plan_id"])
    assert plan["state"] == "AWAITING_APPROVAL"

    with pytest.raises(PermissionError):
        store.approve_plan(plan["plan_id"], operator="FORGED")
    with pytest.raises(PermissionError):
        store.execute_and_verify(plan["plan_id"])

    plan = store.approve_plan(plan["plan_id"], operator="alice_sec")
    plan = store.execute_and_verify(plan["plan_id"])
    assert plan["state"] == "VERIFIED"

    # Reject a second plan
    p2 = store.create_plan(fixture_id=fix["fixture_id"])
    p2 = store.reject_plan(p2["plan_id"], operator="alice_sec", reason="Not needed")
    assert p2["state"] == "REJECTED"

    # Rollback first plan
    rb = store.rollback_plan(plan["plan_id"], operator="alice_sec")
    assert rb["state"] == "ROLLED_BACK" and rb["rollback_done"] is True

    # Reload from SQLite confirms durability
    store2 = InteractiveAppRecoveryStore(db_path=db)
    st = store2.list_state()
    assert len(st["fixtures"]) == 1
    assert len(st["plans"]) == 2
