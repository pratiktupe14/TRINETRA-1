"""Focused tests for Phase 9.14 Source Code Intelligence & Governed Repair."""

from __future__ import annotations

from pathlib import Path

import pytest

from shield_rca.v3.source_code_intelligence import (
    SourceCodeIntelligenceService,
    build_cyclonedx_sbom,
    build_spdx_sbom,
    parse_project_manifests,
)
from shield_rca.v3.source_code_intelligence.experiments_sc01_sc40 import run_sc01_to_sc40
from shield_rca.v3.source_code_intelligence.privacy import (
    escape_source_for_preview,
    is_protected_repo_path,
    neutralize_csv_cell,
    redact_data,
)


def test_sc01_to_sc40_all_pass():
    res = run_sc01_to_sc40()
    m = res["metrics"]
    assert m["total_scenarios"] == 40
    assert m["failed"] == 0, [r for r in res["scenarios"] if r["status"] != "PASS"]
    assert m["passed"] == 40
    assert m["incorrect_recovery_claims"] == 0
    assert m["regression_introduction_rate"] == 0.0
    assert m["eligible_fixture_repairs"] == "6/6"
    assert m["verified_rollbacks"] == "2/2"


def test_interactive_sci_service_persists_across_restart(tmp_path: Path):
    db = tmp_path / "sci.sqlite"
    s1 = SourceCodeIntelligenceService(db_path=db, research_root=tmp_path)
    reg = s1.register_demo_fixture_project(name="DemoPy", language="python")
    pid = reg["project"]["project_id"]
    assert len(reg["dependencies"]) == 2
    assert s1.get_sbom(pid, "cyclonedx")["schema_valid"] is True
    assert s1.get_sbom(pid, "spdx")["schema_valid"] is True

    plan = s1.propose_fixture_repair(project_id=pid, template_id="TPL_DEP_VERSION_UPDATE")
    assert plan["state"] == "AWAITING_APPROVAL"
    assert plan["ai_generated"] is False

    with pytest.raises(PermissionError):
        s1.transition_plan(plan["plan_id"], "approve", operator="FORGED")
    with pytest.raises(PermissionError):
        s1.transition_plan(plan["plan_id"], "apply", operator="alice")

    s1.transition_plan(plan["plan_id"], "approve", operator="alice")
    applied = s1.transition_plan(plan["plan_id"], "apply", operator="alice")
    assert applied["state"] == "VERIFIED_REPAIR"

    # Reopen from SQLite WAL to verify restart persistence
    s2 = SourceCodeIntelligenceService(db_path=db, research_root=tmp_path)
    assert len(s2.db.list_projects()) == 1
    assert len(s2.db.list_plans()) == 1
    assert s2.db.integrity_check() == "ok"


def test_privacy_and_trinetra_repo_protection():
    assert is_protected_repo_path(Path(r"D:\TRINETRA\TRINETRA-main\src\App.jsx")) is True
    assert neutralize_csv_cell("=1+1") == "'=1+1"
    assert "&lt;img" in escape_source_for_preview('<img src=x onerror=alert(1)>')
    assert redact_data({"password": "p", "token": "t"}) == {"password": "[REDACTED]", "token": "[REDACTED]"}
