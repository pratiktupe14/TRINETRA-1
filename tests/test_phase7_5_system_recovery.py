"""Phase 7.5 Automated Test Suite — OS Intelligence, Application Recovery & System Self-Healing."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "configs") not in sys.path:
    sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v2.system_recovery import (
    AuthorizedApplication,
    CapabilityState,
    GuardianSystemRepairPolicy,
    OwnedTestFixture,
    RecoveryCategory,
    RecoveryProposal,
    SystemRecoveryService,
    SystemRecoveryStore,
    VerificationStatus,
    assess_config_drift,
    collect_system_health_observation,
    diagnose_app_dependencies,
    discover_diagnostic_providers,
    export_system_health_schema,
)


def _make_svc(tmp_path: Path) -> SystemRecoveryService:
    return SystemRecoveryService(
        store=SystemRecoveryStore(tmp_path / "recovery_test.db"),
        guardian=GuardianSystemRepairPolicy(),
    )


def test_real_os_health_and_provider_discovery(tmp_path: Path) -> None:
    obs = collect_system_health_observation()
    assert obs.endpoint_id == "LOCAL_HOST"
    assert obs.ram_total_gb and obs.ram_total_gb > 0
    assert obs.disks
    schema = export_system_health_schema(tmp_path / "os_schema.json")
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"

    providers = discover_diagnostic_providers()
    assert len(providers) >= 9
    assert all(p.repair_enabled_on_host is False for p in providers)
    assert any(p.capability_state in (CapabilityState.AVAILABLE, CapabilityState.INSUFFICIENT_PERMISSIONS) for p in providers)


def test_experiment_a_b_c_d_owned_fixture_recovery(tmp_path: Path) -> None:
    fix = OwnedTestFixture(tmp_path)
    try:
        fix.start()
        assert fix.check_health()["ok"] is True

        # EXPERIMENT A — Application failure -> recover -> independent HTTP /health check
        fix.inject_failure()
        assert fix.check_health()["ok"] is False
        res_a = fix.recover_restart()
        assert res_a["verification_status"] == VerificationStatus.VERIFIED_RECOVERED.value
        assert res_a["health_check"]["ok"] is True

        # EXPERIMENT B — Configuration failure -> drift detect -> restore baseline -> verify
        fix.config_path.write_text('{"service": "bad", "api_secret": "FAKE_SECRET_123"}', encoding="utf-8")
        drift = assess_config_drift(fix.baseline_config, fix.config_path, required_keys=["service", "mode", "max_workers"])
        assert drift["drift_detected"] is True
        assert "mode" in drift["missing_required_keys"]
        assert "FAKE_SECRET_123" not in json.dumps(drift)
        res_b = fix.restore_config_from_backup()
        assert res_b["verification_status"] == VerificationStatus.VERIFIED_RECOVERED.value
        assert res_b["config_matches_baseline"] is True

        # EXPERIMENT C — File integrity mismatch -> restore from trusted backup -> verify SHA-256
        fix.data_file.write_text("CORRUPTED_FIXTURE_DATA\n", encoding="utf-8")
        res_c = fix.restore_asset_from_backup()
        assert res_c["verification_status"] == VerificationStatus.VERIFIED_RECOVERED.value
        assert res_c["restored_sha256"] == fix.baseline_asset_sha256
        assert fix.unrelated_file.read_text(encoding="utf-8") == "DO_NOT_TOUCH\n"

        # EXPERIMENT D — Controlled verification failure -> rollback required
        res_d = fix.recover_restart(simulate_verification_fail=True)
        assert res_d["verification_status"] == VerificationStatus.ROLLBACK_REQUIRED.value
        assert fix.unrelated_file.read_text(encoding="utf-8") == "DO_NOT_TOUCH\n"
    finally:
        fix.stop()


def test_config_drift_formats_and_redaction(tmp_path: Path) -> None:
    ini = tmp_path / "app.ini"
    ini.write_text("[main]\nmode = prod\npassword = SUPER_FAKE_PASSWORD\n", encoding="utf-8")
    drift = assess_config_drift({"main": {"mode": "safe"}}, ini)
    assert drift["drift_detected"] is True

    toml_p = tmp_path / "app.toml"
    toml_p.write_text('mode = "safe"\nworkers = 2\n', encoding="utf-8")
    aligned = assess_config_drift({"mode": "safe", "workers": 2}, toml_p)
    assert aligned["drift_detected"] is False


def test_app_registration_dependency_diag_and_rca(tmp_path: Path) -> None:
    svc = _make_svc(tmp_path)
    app_rec = AuthorizedApplication(
        app_id="FIX-001",
        app_name="owned_demo",
        working_dir=str(tmp_path),
        is_owned_fixture=True,
    )
    with pytest.raises(PermissionError):
        svc.register_application(app_rec, authorized=False)
    anchor = Path(tmp_path.resolve().anchor)
    with pytest.raises(ValueError):
        svc.register_application(AuthorizedApplication(app_name="root", working_dir=str(anchor)), authorized=True)
    saved = svc.register_application(app_rec, authorized=True)
    assert saved["authorized_for_recovery"] is True

    deps = svc.check_dependencies(["pytest", "definitely_missing_pkg_xyz_999"])
    assert deps["status"] == "DEPENDENCY_FAILURE"
    assert deps["auto_install_enabled"] is False

    rca = svc.run_rca("INC-75", "FIX-001", ["HTTP 503"], ["EV-1"], failure_hint="APP_CRASH")
    assert rca["is_verified_root_cause"] is False
    assert rca["provider"] == "deterministic_local_rca"
    assert svc.store.integrity_check() == "ok"


def test_guardian_system_repair_policy_24_checks() -> None:
    g = GuardianSystemRepairPolicy()
    g.register_target("FIX-001")

    def _prop(**overrides) -> RecoveryProposal:
        base = dict(
            incident_id="INC-75",
            target_identity="FIX-001",
            category=RecoveryCategory.APPLICATION_RESTART,
            expected_outcome="Restore fixture HTTP 200",
            approval_ref="APR-75",
            verification_criteria={"http_status": 200},
            execution_environment="OWNED_FIXTURE",
        )
        base.update(overrides)
        return RecoveryProposal(**base)

    # Valid proposal passes once, duplicate idempotency fails second time
    ok = _prop(idempotency_key="idem-75-ok")
    d_ok = g.evaluate(ok, expected_plan_hash=ok.plan_hash)
    assert d_ok.allowed is True
    assert len(d_ok.checks) == 24
    d_dup = g.evaluate(ok, expected_plan_hash=ok.plan_hash)
    assert not d_dup.allowed and "19_idempotent" in d_dup.reason

    # Protected Windows service rejected
    p_svc = _prop(target_identity="WinDefend", idempotency_key="k-svc")
    g.register_target("WinDefend")
    assert not g.evaluate(p_svc, expected_plan_hash=p_svc.plan_hash).allowed

    # Arbitrary command override rejected
    p_cmd = _prop(command_override="whoami", idempotency_key="k-cmd")
    assert not g.evaluate(p_cmd, expected_plan_hash=p_cmd.plan_hash).allowed

    # Physical-host OS repair rejected
    p_os = _prop(category=RecoveryCategory.OS_REPAIR_PROPOSAL, execution_environment="HOST_DISABLED", idempotency_key="k-os")
    assert not g.evaluate(p_os, expected_plan_hash=p_os.plan_hash).allowed

    # Missing/expired/revoked approval & tampered hash & experimental model
    p_no_apr = _prop(approval_ref=None, idempotency_key="k-noapr")
    assert not g.evaluate(p_no_apr, expected_plan_hash=p_no_apr.plan_hash).allowed
    p_exp = _prop(expires_at=time.time() - 10, idempotency_key="k-exp")
    assert not g.evaluate(p_exp, expected_plan_hash=p_exp.plan_hash).allowed
    p_rev = _prop(idempotency_key="k-rev")
    assert not g.evaluate(p_rev, expected_plan_hash=p_rev.plan_hash, approval_revoked=True).allowed
    p_hash = _prop(idempotency_key="k-hash")
    assert not g.evaluate(p_hash, expected_plan_hash="TAMPERED").allowed
    p_ml = _prop(is_experimental_model_only=True, idempotency_key="k-ml")
    assert not g.evaluate(p_ml, expected_plan_hash=p_ml.plan_hash).allowed
    p_unauth = _prop(target_identity="USER_APP_UNAUTH", idempotency_key="k-unauth")
    assert not g.evaluate(p_unauth, expected_plan_hash=p_unauth.plan_hash).allowed
    p_trav = _prop(target_identity="../secret", idempotency_key="k-trav")
    assert not g.evaluate(p_trav, expected_plan_hash=p_trav.plan_hash).allowed

    # Emergency stop
    g.set_emergency_stop(True)
    p_es = _prop(idempotency_key="k-es")
    assert not g.evaluate(p_es, expected_plan_hash=p_es.plan_hash).allowed


def test_api_routes_auth_and_overview(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TRINETRA_RECOVERY_DB_PATH", str(tmp_path / "api_recovery.db"))
    import shield_rca.v2.system_recovery.service as svc_mod
    svc_mod._singleton_recovery = None

    from api.main import app
    client = TestClient(app)

    ov = client.get("/api/v1/system-recovery/overview")
    assert ov.status_code == 200
    body = ov.json()
    assert body["safe_mode"] is True
    assert body["physical_host_repair_enabled"] is False
    assert body["os_repair_lab_status"] == "OS_REPAIR_LAB_VALIDATION_PENDING"

    for path, payload in (
        ("/api/v1/system-recovery/collect", {}),
        ("/api/v1/system-recovery/providers/discover", {}),
        ("/api/v1/system-recovery/applications/register", {"app": {"app_name": "x", "working_dir": str(tmp_path)}, "authorized": False}),
        ("/api/v1/system-recovery/rca", {"incident_id": "INC-1", "target_id": "T-1", "symptoms": ["err"]}),
        ("/api/v1/system-recovery/dependencies/check", {"declared": ["pytest"]}),
    ):
        resp = client.post(path, json=payload)
        assert resp.status_code == 401, f"Expected 401 for unauthenticated POST {path}, got {resp.status_code}"


def test_protected_ml_artifacts_sha256_preserved() -> None:
    manifest_path = ROOT / "docs" / "TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest["protected_artifacts"]
    ml_entries = {k: v for k, v in entries.items() if not k.endswith("cyberheal.db")}
    assert len(ml_entries) == 8
    for rel_path, meta in ml_entries.items():
        p = ROOT / rel_path
        assert p.is_file(), f"Missing protected ML artifact: {p}"
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        assert digest == meta["sha256"], f"SHA-256 mismatch on {p}"
