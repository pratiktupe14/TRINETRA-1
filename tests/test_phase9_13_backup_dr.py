"""Focused tests for Phase 9.13 Backup, Disaster Recovery & Ransomware Resilience."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from shield_rca.v3.backup_disaster_recovery import (
    AESGCMEncryptionAdapter,
    BackupChainError,
    BackupDisasterRecoveryService,
    BackupEngine,
    BackupScheduler,
    CapacityForecaster,
    EphemeralTestKeyProvider,
    RepositoryRegistry,
    RetentionManager,
    SourceRegistry,
)
from shield_rca.v3.backup_disaster_recovery.config import BackupType, SourceType
from shield_rca.v3.backup_disaster_recovery.contracts import BackupSourceSpec, RetentionPolicySpec
from shield_rca.v3.backup_disaster_recovery.experiments_br01_br40 import run_br01_to_br40
from shield_rca.v3.backup_disaster_recovery.privacy_and_auth import (
    assert_safe_relative_name,
    is_safe_restore_destination,
    redact_sensitive,
)


def test_br01_to_br40_all_pass():
    res = run_br01_to_br40()
    m = res["metrics"]
    assert m["total_scenarios"] == 40
    assert m["failed"] == 0, [r for r in res["scenarios"] if r["outcome"] != "PASS"]
    assert m["passed"] == 40
    assert m["plaintext_keys_exposed"] == 0
    assert m["host_remediations_executed"] == 0
    assert res["readiness_321"]["overall_321_met"] is False
    assert res["readiness_321"]["immutability_verified"] is False
    assert res["key_provider"]["plaintext_key_exposed"] is False
    assert len(res["benchmarks"]) >= 3


def test_encryption_wrong_key_and_tamper_rejection():
    kp = EphemeralTestKeyProvider()
    k1 = kp.create_key("k1")
    k2 = kp.rotate_key()
    enc = AESGCMEncryptionAdapter(kp)
    blob, used = enc.encrypt_bytes(b"secret payload", aad=b"bkp1|a.txt", key_id=k2)
    assert used == k2
    assert enc.decrypt_bytes(blob, aad=b"bkp1|a.txt", key_id=k2) == b"secret payload"
    with pytest.raises(PermissionError):
        enc.decrypt_bytes(blob, aad=b"bkp1|a.txt", key_id=k1)
    with pytest.raises(PermissionError):
        enc.decrypt_bytes(blob, aad=b"bkp1|WRONG", key_id=k2)
    red = redact_sensitive({"encryption_key": "abc", "key_id": "k1", "api_token": "xyz"})
    assert red["encryption_key"] == "[REDACTED]"
    assert red["api_token"] == "[REDACTED]"
    assert red["key_id"] == "k1"


def test_path_traversal_and_protected_destination_rejected(tmp_path: Path):
    allowed = tmp_path / "safe_root"
    allowed.mkdir()
    ok, _ = is_safe_restore_destination(allowed / "sub", [allowed])
    assert ok is True
    bad1, _ = is_safe_restore_destination(allowed / ".." / "escape", [allowed])
    assert bad1 is False
    bad2, _ = is_safe_restore_destination(Path(r"C:\Windows\System32"), [allowed])
    assert bad2 is False
    bad3, _ = is_safe_restore_destination(allowed / "cyberheal.db", [allowed])
    assert bad3 is False
    with pytest.raises(ValueError):
        assert_safe_relative_name("../evil.txt")


def test_interactive_service_persists_across_restart(tmp_path: Path):
    db = tmp_path / "bdr.sqlite"
    repo = tmp_path / "repos"
    s1 = BackupDisasterRecoveryService(db_path=db, repo_root=repo, research_root=tmp_path)
    src = s1.register_demo_source(name="UnitDemo", source_type="DOCUMENTS")
    b1 = s1.create_interactive_backup(source_id=src["source_id"], backup_type="FULL_BACKUP")
    assert b1["verification"]["verified"] is True
    b2 = s1.create_interactive_backup(source_id=src["source_id"], backup_type="INCREMENTAL_BACKUP", mutate_before=True)
    assert b2["verification"]["verified"] is True
    req = s1.request_restore(backup_id=b2["backup"]["backup_id"], operator="alice")
    with pytest.raises(PermissionError):
        s1.transition_restore(req["request_id"], "approve", operator="FORGED")
    s1.transition_restore(req["request_id"], "approve", operator="alice")
    ex = s1.transition_restore(req["request_id"], "execute", operator="alice")
    assert ex["state"] == "VERIFIED"
    rb = s1.transition_restore(req["request_id"], "rollback", operator="alice")
    assert rb["state"] == "ROLLED_BACK"

    # Reopen from SQLite to confirm persistence
    s2 = BackupDisasterRecoveryService(db_path=db, repo_root=repo, research_root=tmp_path)
    assert len(s2.db.list_sources()) == 1
    assert len(s2.db.list_backups()) == 2
    assert len(s2.db.list_restore_reqs()) == 1
    assert s2.db.integrity_check() == "ok"


def test_circular_chain_and_capacity_insufficient_history(tmp_path: Path):
    repos = RepositoryRegistry(tmp_path / "r")
    eng = BackupEngine(repos)
    assert CapacityForecaster.forecast_bytes([1.0, 2.0])["status"] == "INSUFFICIENT_HISTORY"
    src_dir = tmp_path / "s"
    src_dir.mkdir()
    (src_dir / "a.txt").write_text("hi", encoding="utf-8")
    spec = BackupSourceSpec(source_id="s1", source_type=SourceType.DOCUMENTS, fixture_id="f1", source_path=str(src_dir))
    m1 = eng.create_backup(spec, backup_type=BackupType.FULL_BACKUP)
    m2 = eng.create_backup(spec, backup_type=BackupType.INCREMENTAL_BACKUP, parent_backup_id=m1.backup_id)
    # Force a synthetic cycle to verify cycle detector rejects it
    m1.parent_reference = m2.backup_id
    with pytest.raises(BackupChainError):
        eng.resolve_chain(m2.backup_id)
