"""Focused tests for Phase 9.15 Endpoint Protection & Governed Containment."""

from __future__ import annotations

from pathlib import Path

import pytest

from shield_rca.v3.endpoint_protection import EndpointProtectionService
from shield_rca.v3.endpoint_protection.experiments_ep01_ep50 import run_ep01_to_ep50


def test_ep01_to_ep50_all_pass():
    res = run_ep01_to_ep50()
    m = res["metrics"]
    assert m["total_scenarios"] == 50
    assert m["failed"] == 0, [r for r in res["scenarios"] if r["status"] != "PASS"]
    assert m["passed"] == 50
    assert m["unauthorized_host_modifications"] == 0
    assert m["real_firewall_changes"] == 0
    assert m["real_processes_terminated"] == 0
    assert m["real_devices_isolated"] == 0
    assert m["user_files_quarantined"] == 0
    assert m["incorrect_recovery_claims"] == 0


def test_interactive_epr_service_persists_across_restart(tmp_path: Path):
    db = tmp_path / "epr.sqlite"
    s1 = EndpointProtectionService(db_path=db, research_root=tmp_path)
    prop = s1.create_containment_proposal(target_fixture_id="fix_demo_01", proposal_type="FIXTURE_QUARANTINE")
    assert prop["state"] == "AWAITING_APPROVAL"

    with pytest.raises(PermissionError):
        s1.transition_proposal(prop["proposal_id"], "approve", operator="FORGED")
    with pytest.raises(PermissionError):
        s1.transition_proposal(prop["proposal_id"], "quarantine", operator="alice")

    s1.transition_proposal(prop["proposal_id"], "approve", operator="alice")
    q = s1.transition_proposal(prop["proposal_id"], "quarantine", operator="alice")
    assert q["state"] == "QUARANTINED_FIXTURE"
    r = s1.transition_proposal(prop["proposal_id"], "restore", operator="alice")
    assert r["state"] == "RESTORED_VERIFIED"

    fp = s1.review_finding(finding_id="fnd_x", state="FALSE_POSITIVE", operator="alice", rationale="Benign fixture")
    assert fp["modifies_av_exclusions"] is False

    # Reopen from SQLite WAL to verify restart persistence
    s2 = EndpointProtectionService(db_path=db, research_root=tmp_path)
    assert len(s2.db.list_proposals()) == 1
    assert len(s2.db.list_quarantine()) == 1
    assert len(s2.db.list_reviews()) == 1
    assert s2.db.integrity_check() == "ok"
