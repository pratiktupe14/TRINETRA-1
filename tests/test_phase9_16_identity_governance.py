"""Focused tests for Phase 9.16 Enterprise Identity Governance & Zero Trust."""

from __future__ import annotations

from pathlib import Path

import pytest

from shield_rca.v3.identity_governance import IdentityGovernanceService
from shield_rca.v3.identity_governance.experiments_ig01_ig60 import run_ig01_to_ig60


def test_ig01_to_ig60_all_pass():
    res = run_ig01_to_ig60()
    m = res["metrics"]
    assert m["total_scenarios"] == 60
    assert m["failed"] == 0, [r for r in res["scenarios"] if r["status"] != "PASS"]
    assert m["passed"] == 60
    assert m["real_passwords_collected"] == 0
    assert m["real_tokens_collected"] == 0
    assert m["real_account_modifications"] == 0
    assert m["real_password_resets"] == 0
    assert m["real_sessions_revoked"] == 0
    assert m["unauthorized_directory_connections"] == 0
    assert m["incorrect_recovery_claims"] == 0


def test_interactive_igv_service_persists_across_restart(tmp_path: Path):
    db = tmp_path / "igv.sqlite"
    s1 = IdentityGovernanceService(db_path=db, research_root=tmp_path)
    imp = s1.import_synthetic_fixture(tenant_namespace="ns_test")
    assert len(imp["records"]) == 3
    assert imp["passwords_stored"] == 0
    assert "password" in imp["credential_fields_stripped"]

    tid = imp["records"][0]["identity_ref"]
    c = s1.create_campaign(tenant_namespace="ns_test", title="Access Review", reviewer_ref="mgr_01", target_identity_ref=tid)
    with pytest.raises(PermissionError):
        s1.decide_campaign(c["campaign_id"], "APPROVED", operator=tid, rationale="self")
    dec = s1.decide_campaign(c["campaign_id"], "APPROVED", operator="mgr_01", rationale="Valid role")
    assert dec["decision"] == "APPROVED" and dec["account_mutation_triggered"] is False

    zt = s1.evaluate_zero_trust({"identity_assurance": "HIGH", "mfa_state": "REGISTERED", "device_posture": "COMPLIANT", "resource_sensitivity": "CRITICAL", "authorized": True})
    assert zt["outcome"] == "REQUIRE_ADDITIONAL_VERIFICATION" and zt["enforced_live"] is False

    s2 = IdentityGovernanceService(db_path=db, research_root=tmp_path)
    assert len(s2.db.list_identities("ns_test")) == 3
    assert len(s2.db.list_campaigns()) == 1
    assert len(s2.db.list_policy_evals()) == 1
    assert s2.db.integrity_check() == "ok"
