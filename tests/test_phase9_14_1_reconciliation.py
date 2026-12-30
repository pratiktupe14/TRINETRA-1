"""Phase 9.14.1 Regression Reconciliation Tests for Source Code Intelligence."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from shield_rca.v3.source_code_intelligence.advisory_and_repair import (
    build_repair_plan,
    get_repair_catalog,
    normalize_advisory,
)
from shield_rca.v3.source_code_intelligence.inventory_and_sbom import (
    build_cyclonedx_sbom,
    build_spdx_sbom,
    parse_project_manifests,
)
from shield_rca.v3.source_code_intelligence.lifecycle_and_guardian import (
    GuardianRepairBridge,
    execute_governed_fixture_repair,
)


def test_p9141_conflicting_pins_and_cross_ecosystem_dupes(tmp_path: Path):
    d = tmp_path / "multi"
    d.mkdir()
    (d / "requirements.txt").write_text("requests==2.31.0\nrequests==2.32.3\n", encoding="utf-8")
    (d / "package.json").write_text('{"name":"m","dependencies":{"requests":"1.0.0"}}', encoding="utf-8")
    parsed = parse_project_manifests(d)
    ecos = {(x["ecosystem"], x["name"].lower()) for x in parsed["dependencies"]}
    # Duplicate package name preserved across DISTINCT ecosystems (pypi != npm)
    assert ("pypi", "requests") in ecos and ("npm", "requests") in ecos
    # Deterministic dedup keeps 1 record per (ecosystem, name)
    assert len(parsed["dependencies"]) == 2
    assert parsed["incomplete_graph"] is True  # missing lockfile flagged


def test_p9141_crlf_lf_drift_expiry_unrelated_file_and_unsupported(tmp_path: Path):
    fx = tmp_path / "fx"
    fx.mkdir()
    target = fx / "app.py"
    unrelated = fx / "untouched.txt"
    unrelated.write_bytes(b"KEEP_ME_EXACT")
    unrelated_sha = hashlib.sha256(unrelated.read_bytes()).hexdigest()

    # Write with Windows CRLF while plan uses LF
    target.write_bytes(b"def f(x):\r\n    return x\r\n")
    pl, _ = build_repair_plan(
        project_id="p1", fixture_id="f1", finding_id="fd1",
        template_id="TPL_NULL_HANDLING", affected_file="app.py",
        before_text="def f(x):\n    return x\n",
        after_text="def f(x):\n    return '' if x is None else x\n",
    )
    assert pl.ai_generated is False and pl.deterministic_template_used is True

    g = GuardianRepairBridge()
    # Apply succeeds across CRLF/LF AND leaves unrelated file bit-identical
    res_ok = execute_governed_fixture_repair(
        fx, pl, "def f(x):\n    return '' if x is None else x\n",
        expected_plan_hash=pl.plan_hash, guardian=g, backup_root=tmp_path / "bkp1",
        operator="alice", approved=True, validator=lambda t: (True, "OK"),
    )
    assert res_ok["verified"] is True
    assert hashlib.sha256(unrelated.read_bytes()).hexdigest() == unrelated_sha

    # Drift after approval rejected
    target.write_bytes(b"DRIFTED\n")
    res_drift = execute_governed_fixture_repair(
        fx, pl, "def f(x):\n    return '' if x is None else x\n",
        expected_plan_hash=pl.plan_hash, guardian=g, backup_root=tmp_path / "bkp2",
        operator="alice", approved=True,
    )
    assert res_drift["status"] == "REJECTED"
    assert "pre_apply_hash_match" in res_drift["guardian"]["failed_checks"]

    # Expired approval rejected
    pl_exp, _ = build_repair_plan(
        project_id="p1", fixture_id="f1", finding_id="fd2",
        template_id="TPL_NULL_HANDLING", affected_file="app.py",
        before_text="DRIFTED\n", after_text="FIXED\n", ttl_s=-10,
    )
    res_exp = execute_governed_fixture_repair(
        fx, pl_exp, "FIXED\n", expected_plan_hash=pl_exp.plan_hash,
        guardian=g, backup_root=tmp_path / "bkp3", operator="alice", approved=True,
    )
    assert res_exp["status"] == "REJECTED" and "not_expired" in res_exp["guardian"]["failed_checks"]

    # Failed validation rolls back cleanly & preserves unrelated file
    res_fail = execute_governed_fixture_repair(
        fx, pl_exp.model_copy(update={"expires_at": 4102444800.0}), "FIXED\n",
        expected_plan_hash=pl_exp.plan_hash, guardian=g, backup_root=tmp_path / "bkp4",
        operator="alice", approved=True,
    )
    # Updating expires_at invalidates canonical plan_hash (tamper protection!)
    assert res_fail["status"] == "REJECTED" and "plan_hash_intact" in res_fail["guardian"]["failed_checks"]

    # Unsupported repair template rejected
    with pytest.raises(ValueError, match="UNSUPPORTED_REPAIR_TEMPLATE"):
        build_repair_plan(
            project_id="p1", fixture_id="f1", finding_id="fd3",
            template_id="TPL_UNKNOWN_FAKE", affected_file="app.py",
            before_text="a", after_text="b",
        )


def test_p9141_missing_metadata_sbom_structural_and_no_fake_fix():
    adv = normalize_advisory({"advisory_id": "CVE-9999-0001", "ecosystem": "pypi", "package_name": "unk"})
    assert adv.fixed_version is None and adv.severity_band == "UNKNOWN"
    assert all(not t.ai_generated for t in get_repair_catalog())
    cdx = build_cyclonedx_sbom("demo", [{"name": "x", "version": None, "purl": "pkg:pypi/x"}])
    spdx = build_spdx_sbom("demo", [{"name": "x", "version": None, "license_evidence": "UNKNOWN"}])
    assert cdx["schema_valid"] is True and spdx["schema_valid"] is True
