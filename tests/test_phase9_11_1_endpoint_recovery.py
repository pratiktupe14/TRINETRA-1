"""Focused tests for Phase 9.11.1 endpoint recovery contracts & fixture validation."""

from __future__ import annotations

from shield_rca.v3.endpoint_intelligence.recovery_contracts import (
    build_endpoint_recovery_plan,
    evaluate_endpoint_recovery_plan,
    run_phase9_11_1_validation,
)


def test_phase9_11_1_platform_and_fixture_recovery():
    res = run_phase9_11_1_validation()
    assert res["platform"]["host_execution_enabled"] is False
    assert res["actual_linux_host_validated"] is False
    assert res["windows_style_fixture"]["verified"] is True
    assert res["windows_style_fixture"]["rollback_verified"] is True
    assert res["linux_style_fixture"]["verified"] is True
    assert res["linux_style_fixture"]["rollback_verified"] is True
    assert res["linux_style_fixture"]["actual_linux_host_validated"] is False
    assert res["host_remediation_blocked"] is True
    assert len(res["audit_matrix"]) >= 18
    assert res["backup_readiness"]["off_device_configured"] is False
    assert res["backup_readiness"]["immutable_storage_verified"] is False


def test_phase9_11_1_guardian_rejects_tampered_revoked_expired_plans():
    plan = build_endpoint_recovery_plan(
        endpoint_ref="ep_test",
        fixture_id="fix_01",
        capability_id="EP_FIXTURE_CONFIG_RESTORE",
        platform_style="windows",
        ttl_seconds=60,
    )
    ok = evaluate_endpoint_recovery_plan(plan, expected_hash=plan["plan_hash"], approved=True)
    assert ok["allowed"] is True

    rev = evaluate_endpoint_recovery_plan(plan, expected_hash=plan["plan_hash"], approved=True, revoked=True)
    assert rev["allowed"] is False and "not_revoked" in rev["failed_checks"]

    tamp = {**plan, "fixture_id": "other_fixture"}
    bad = evaluate_endpoint_recovery_plan(tamp, expected_hash=plan["plan_hash"], approved=True)
    assert bad["allowed"] is False and "plan_hash_valid" in bad["failed_checks"]

    unapp = evaluate_endpoint_recovery_plan(plan, expected_hash=plan["plan_hash"], approved=False)
    assert unapp["allowed"] is False and "human_approved" in unapp["failed_checks"]
