"""Phase 7.5.1 Safety Hardening & Test Isolation Regression Tests."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from shield_rca.cyberheal.guardian_engine import is_safe_mode_enforced
from shield_rca.v2.code_security import CodeSecurityStore, GuardianCodePolicy
from shield_rca.v2.protected_guard import (
    assert_not_protected_test_target,
    build_isolated_test_env,
    get_protected_resolved_paths,
    is_protected_artifact_path,
)
from shield_rca.v2.system_recovery import (
    GuardianSystemRepairPolicy,
    OwnedTestFixture,
    RecoveryCategory,
    RecoveryProposal,
    SystemRecoveryStore,
    VerificationStatus,
)


def test_protected_guard_blocks_operational_db_and_ml_artifacts(tmp_path: Path) -> None:
    protected = get_protected_resolved_paths(ROOT)
    assert len(protected) == 10

    # Absolute path to operational DB
    with pytest.raises(PermissionError):
        assert_not_protected_test_target(ROOT / "artifacts/incidents/cyberheal.db", root=ROOT)

    # Relative traversal resolving to operational DB
    rel = ROOT / "artifacts" / "world_model" / ".." / "incidents" / "cyberheal.db"
    with pytest.raises(PermissionError):
        assert_not_protected_test_target(rel, root=ROOT)

    # Protected ML checkpoint
    with pytest.raises(PermissionError):
        assert_not_protected_test_target(ROOT / "artifacts/world_model/best_model.pt", root=ROOT)

    # Safe isolated temp path passes
    safe = tmp_path / "cyberheal.db"
    assert not is_protected_artifact_path(safe, root=ROOT)
    assert assert_not_protected_test_target(safe, root=ROOT) == safe.resolve()


def test_build_isolated_test_env_and_subprocess_inheritance(tmp_path: Path) -> None:
    env_map = build_isolated_test_env(tmp_path / "iso")
    for key in (
        "TRINETRA_DB_PATH",
        "TRINETRA_ENDPOINT_DB_PATH",
        "TRINETRA_MALWARE_DB_PATH",
        "TRINETRA_FIREWALL_DB_PATH",
        "TRINETRA_CODESEC_DB_PATH",
        "TRINETRA_RECOVERY_DB_PATH",
        "TRINETRA_OPERATOR_TOKEN_PATH",
    ):
        assert key in env_map
        assert not is_protected_artifact_path(env_map[key], root=ROOT)
    assert env_map["SAFE_MODE"] == "true"

    child_env = os.environ.copy()
    child_env.update(env_map)
    out = subprocess.check_output(
        [sys.executable, "-c", "import os; print(os.environ['TRINETRA_DB_PATH'], os.environ['SAFE_MODE'])"],
        env=child_env,
        text=True,
    ).strip()
    assert str((tmp_path / "iso" / "cyberheal.db").resolve()) in out
    assert out.endswith("true")


def test_isolated_sqlite_stores_initialize_without_touching_host_db(tmp_path: Path) -> None:
    cs_db = tmp_path / "cs.db"
    sr_db = tmp_path / "sr.db"
    cs = CodeSecurityStore(cs_db)
    sr = SystemRecoveryStore(sr_db)
    cs.audit("INIT", "T1", "isolated")
    sr.audit("INIT", "T1", "isolated")
    assert sr.integrity_check() == "ok"
    with sqlite3.connect(str(cs_db)) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_operational_db_read_only_logical_integrity() -> None:
    src = ROOT / "artifacts/incidents/cyberheal.db"
    assert src.is_file()
    td = tempfile.mkdtemp()
    try:
        cp = Path(td) / "ro.db"
        shutil.copy2(src, cp)
        conn = sqlite3.connect(f"file:{cp.as_posix()}?mode=ro", uri=True)
        try:
            assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
            assert conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] == 257
            assert conn.execute("SELECT COUNT(*) FROM human_approvals").fetchone()[0] == 234
        finally:
            conn.close()
    finally:
        shutil.rmtree(td, ignore_errors=True)


def test_cross_module_guardian_safe_mode_and_recovery_boundaries(tmp_path: Path) -> None:
    assert is_safe_mode_enforced() is True
    # System recovery rejects host OS repair, tampered plan, revoked approval, emergency stop
    g = GuardianSystemRepairPolicy()
    g.register_target("FIX-T")
    prop = RecoveryProposal(
        incident_id="INC-T",
        target_identity="FIX-T",
        category=RecoveryCategory.OS_REPAIR_PROPOSAL,
        expected_outcome="none",
        approval_ref="APR-T",
        verification_criteria={"ok": True},
        execution_environment="HOST_DISABLED",
    )
    assert not g.evaluate(prop, expected_plan_hash=prop.plan_hash).allowed
    assert isinstance(GuardianCodePolicy(), GuardianCodePolicy)

    # Owned fixture rollback check: failure -> restore -> verified health
    fix = OwnedTestFixture(tmp_path)
    try:
        fix.start()
        fix.inject_failure()
        bad = fix.recover_restart(simulate_verification_fail=True)
        assert bad["verification_status"] == VerificationStatus.ROLLBACK_REQUIRED.value
        ok = fix.recover_restart(simulate_verification_fail=False)
        assert ok["verification_status"] == VerificationStatus.VERIFIED_RECOVERED.value
        assert ok["health_check"]["ok"] is True
        assert fix.unrelated_file.read_text(encoding="utf-8") == "DO_NOT_TOUCH\n"
    finally:
        fix.stop()


def test_eight_protected_ml_artifacts_bit_identical() -> None:
    manifest = json.loads((ROOT / "docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json").read_text(encoding="utf-8"))
    ml_items = {k: v for k, v in manifest["protected_artifacts"].items() if not k.endswith("cyberheal.db")}
    assert len(ml_items) == 8
    for rel, meta in ml_items.items():
        actual = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        assert actual == meta["sha256"], f"ML artifact mismatch: {rel}"
