"""Phase 7.7 Automated Test Suite — Backup Intelligence, Ransomware Assessment & Data Recovery."""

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

from shield_rca.v2.backup_recovery import (
    BackupManifest,
    BackupRecoveryService,
    BackupRecoveryStore,
    DataRecoveryPlan,
    DataVerificationStatus,
    GuardianDataRecoveryPolicy,
    ProtectionScope,
    RansomwarePosture,
    RecoveryPointStatus,
    discover_backup_providers,
    export_protected_data_schema,
)


def _make_svc(tmp_path: Path) -> BackupRecoveryService:
    return BackupRecoveryService(
        store=BackupRecoveryStore(tmp_path / "bkp_test.db"),
        guardian=GuardianDataRecoveryPolicy(),
        repo_root=tmp_path / "bkp_repo",
    )


def test_providers_and_schema_export(tmp_path: Path) -> None:
    provs = discover_backup_providers()
    assert len(provs) == 4
    states = {p["provider_id"]: p["state"] for p in provs}
    assert states["local_versioned_backup"] == "AVAILABLE"
    assert states["immutable_cloud_lock"] == "UNCONFIGURED"
    schema = export_protected_data_schema(tmp_path / "scope_schema.json")
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"


def test_experiments_a_to_g_real_backup_and_restoration(tmp_path: Path) -> None:
    svc = _make_svc(tmp_path)
    src = tmp_path / "owned_fixture"
    src.mkdir()
    (src / "notes.txt").write_bytes(b"VERSION_1_CONTENT\n")
    (src / "cfg.json").write_bytes(b'{"mode":"safe"}\n')
    # Protected suffix must be skipped automatically
    (src / "skip.pt").write_bytes(b"NOT_BACKED_UP")

    scope_obj = ProtectionScope(scope_id="SCOPE-FX", display_name="fixture", authorized_dir=str(src), is_owned_fixture=True)
    with pytest.raises(PermissionError):
        svc.register_scope(scope_obj, owner_authorized=False)
    with pytest.raises(ValueError):
        svc.register_scope(ProtectionScope(display_name="root", authorized_dir=str(Path(tmp_path.resolve().anchor))), owner_authorized=True)
    svc.register_scope(scope_obj, owner_authorized=True)

    # EXP A — Verified full backup
    b1_res = svc.run_backup("SCOPE-FX")
    b1 = b1_res["backup"]
    assert b1["version_number"] == 1
    assert b1["file_count"] == 2
    assert "skip.pt" not in b1["files"]
    assert svc.verify_backup(b1["backup_id"])["ok"] is True

    # EXP B — Edit file & create version 2; verify version 1 remains intact
    (src / "notes.txt").write_bytes(b"VERSION_2_CONTENT\n")
    b2 = svc.run_backup("SCOPE-FX")["backup"]
    assert b2["version_number"] == 2
    assert b2["files"]["notes.txt"]["sha256"] != b1["files"]["notes.txt"]["sha256"]
    assert svc.verify_backup(b1["backup_id"])["ok"] is True

    # EXP C — Ransomware heuristic assessment (normal vs suspected)
    a_norm = svc.assess_ransomware("SCOPE-FX", modifications=1, renames=0, deletions=0, evidence_refs=["EV-1"])
    assert a_norm["posture"] == RansomwarePosture.NORMAL_ACTIVITY.value
    a_susp = svc.assess_ransomware("SCOPE-FX", modifications=25, renames=12, deletions=0, evidence_refs=["EV-2"])
    assert a_susp["posture"] == RansomwarePosture.SUSPECTED_RANSOMWARE_BEHAVIOUR.value

    # EXP D — Verified restoration of v1 to separate directory
    dest_ok = tmp_path / "restored_v1"
    plan_d = DataRecoveryPlan(
        incident_id="INC-D",
        scope_id="SCOPE-FX",
        recovery_point_id=b1_res["recovery_point"]["recovery_point_id"],
        backup_id=b1["backup_id"],
        restore_destination=str(dest_ok),
        affected_files=["notes.txt", "cfg.json"],
        approval_ref="APR-D",
    )
    res_d = svc.execute_restoration(plan_d, expected_plan_hash=plan_d.plan_hash)
    assert res_d["allowed"] is True
    assert res_d["restoration"]["verification_status"] == DataVerificationStatus.VERIFIED_RECOVERED.value
    assert (dest_ok / "notes.txt").read_bytes() == b"VERSION_1_CONTENT\n"

    # EXP E — Corrupted backup copy rejected
    corrupted = Path(b2["backup_dir"]) / "payload" / "notes.txt"
    corrupted.write_bytes(b"CORRUPTED_BYTES\n")
    v_bad = svc.verify_backup(b2["backup_id"])
    assert v_bad["ok"] is False
    assert v_bad["status"] == RecoveryPointStatus.CORRUPTED.value
    assert svc.verify_backup(b1["backup_id"])["ok"] is True

    # EXP F — Controlled restoration failure triggers staging cleanup
    plan_f = DataRecoveryPlan(
        incident_id="INC-F",
        scope_id="SCOPE-FX",
        recovery_point_id=b1_res["recovery_point"]["recovery_point_id"],
        backup_id=b1["backup_id"],
        restore_destination=str(tmp_path / "restored_fail"),
        affected_files=["notes.txt"],
        approval_ref="APR-F",
    )
    res_f = svc.execute_restoration(plan_f, expected_plan_hash=plan_f.plan_hash, simulate_failure=True)
    assert res_f["restoration"]["verification_status"] == DataVerificationStatus.RECOVERY_FAILED.value
    assert res_f["restoration"]["rolled_back_staging"] is True

    # EXP G — Unauthorized out-of-scope restore rejected
    plan_g = DataRecoveryPlan(
        incident_id="INC-G",
        scope_id="SCOPE-UNAUTH",
        recovery_point_id="RP-X",
        backup_id=b1["backup_id"],
        restore_destination=str(tmp_path / "unauth_dest"),
        affected_files=["notes.txt"],
        approval_ref="APR-G",
    )
    assert svc.execute_restoration(plan_g, expected_plan_hash=plan_g.plan_hash)["allowed"] is False
    assert not (tmp_path / "unauth_dest").exists()
    assert svc.store.integrity_check() == "ok"


def test_guardian_data_recovery_policy_25_checks(tmp_path: Path) -> None:
    g = GuardianDataRecoveryPolicy()
    scope = ProtectionScope(scope_id="SC-1", display_name="s", authorized_dir=str(tmp_path), owner_authorized=True)

    def _plan(**overrides) -> DataRecoveryPlan:
        base = dict(
            incident_id="INC-77",
            scope_id="SC-1",
            recovery_point_id="RP-1",
            backup_id="BKP-1",
            restore_destination=str(tmp_path / "restore_out"),
            affected_files=["a.txt"],
            approval_ref="APR-77",
        )
        base.update(overrides)
        return DataRecoveryPlan(**base)

    ok = _plan(idempotency_key="k-ok")
    d = g.evaluate(ok, scope, expected_plan_hash=ok.plan_hash)
    assert d.allowed is True and len(d.checks) == 25
    assert not g.evaluate(ok, scope, expected_plan_hash=ok.plan_hash).allowed
    p_del = _plan(delete_backups_requested=True, idempotency_key="k-del")
    assert not g.evaluate(p_del, scope, expected_plan_hash=p_del.plan_hash).allowed
    p_trav = _plan(affected_files=["../secret"], idempotency_key="k-trav")
    assert not g.evaluate(p_trav, scope, expected_plan_hash=p_trav.plan_hash).allowed
    p_prot = _plan(restore_destination=str(ROOT / "artifacts/incidents/cyberheal.db"), idempotency_key="k-prot")
    assert not g.evaluate(p_prot, scope, expected_plan_hash=p_prot.plan_hash).allowed
    p_ow = _plan(conflict_strategy="OVERWRITE_EXPLICIT_AUTH", idempotency_key="k-ow")
    assert not g.evaluate(p_ow, scope, expected_plan_hash=p_ow.plan_hash).allowed
    p_exp = _plan(expires_at=time.time() - 5, idempotency_key="k-exp")
    assert not g.evaluate(p_exp, scope, expected_plan_hash=p_exp.plan_hash).allowed
    g.set_emergency_stop(True)
    p_es = _plan(idempotency_key="k-es")
    assert not g.evaluate(p_es, scope, expected_plan_hash=p_es.plan_hash).allowed


def test_api_routes_auth_and_overview(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TRINETRA_BACKUP_DB_PATH", str(tmp_path / "api_bkp.db"))
    monkeypatch.setenv("TRINETRA_BACKUP_REPO_DIR", str(tmp_path / "api_repo"))
    import shield_rca.v2.backup_recovery.service as svc_mod
    svc_mod._singleton_backup = None

    from api.main import app
    client = TestClient(app)

    ov = client.get("/api/v1/backup-recovery/overview")
    assert ov.status_code == 200
    body = ov.json()
    assert body["safe_mode"] is True
    assert body["auto_delete_enabled"] is False
    assert body["immutable_backup_available"] is False

    for path, payload in (
        ("/api/v1/backup-recovery/scopes/register", {"scope": {"display_name": "x", "authorized_dir": str(tmp_path)}, "owner_authorized": False}),
        ("/api/v1/backup-recovery/backups/run", {"scope_id": "NONE"}),
        ("/api/v1/backup-recovery/ransomware/assess", {"scope_id": "NONE"}),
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
