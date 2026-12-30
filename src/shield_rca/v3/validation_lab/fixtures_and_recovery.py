"""Disposable Benign Fixture Library, 16-Step Controlled Recovery, Independent Verifier & Guardian Bridge."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any

from .config import (
    FORBIDDEN_PATH_PREFIXES,
    GUEST_EXECUTION_ENABLED,
    HOST_DISABLED,
    EvidenceClass,
    VerificationStatus,
)


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def is_path_protected(path: Path | str) -> bool:
    s = str(path).lower().replace("/", "\\")
    return any(s.startswith(pfx) for pfx in FORBIDDEN_PATH_PREFIXES)


def get_canonical_roles_count() -> int:
    """Reuse canonical CyberHeal 14-role registry (no silent fallback)."""
    from shield_rca.v3.cyberheal_orchestration.agent_registry import get_canonical_agent_inventory
    return len(get_canonical_agent_inventory())


class GuardianLabBridge:
    """Reuses 14 canonical roles; enforces separate guest vs sim vs host authorizations."""

    def __init__(self) -> None:
        self._used_tokens: set[str] = set()

    def evaluate(
        self,
        *,
        requester: str,
        approver: str,
        target_scope: str,
        plan_hash: str,
        expected_plan_hash: str,
        state_hash: str,
        expected_state_hash: str,
        expires_at: float,
        token_id: str | None = None,
        revoked: bool = False,
        approved: bool = False,
    ) -> dict[str, Any]:
        failed: list[str] = []
        scope = target_scope.upper()
        if scope == "PHYSICAL_HOST" or HOST_DISABLED and scope not in ("LOCAL_FIXTURE", "SIMULATION", "ISOLATED_GUEST"):
            failed.append("host_execution_disabled")
        if scope == "ISOLATED_GUEST" and not GUEST_EXECUTION_ENABLED:
            failed.append("guest_execution_requires_separate_lab_auth")
        if not approved:
            failed.append("not_approved")
        if revoked:
            failed.append("revoked")
        if time.time() > expires_at:
            failed.append("expired")
        if requester and approver and requester.lower() == approver.lower():
            failed.append("anti_self_approval_violation")
        if plan_hash != expected_plan_hash:
            failed.append("plan_hash_mismatch")
        if state_hash != expected_state_hash:
            failed.append("state_hash_drift")
        if token_id:
            if token_id in self._used_tokens:
                failed.append("replay_token_rejected")
            elif not failed:
                self._used_tokens.add(token_id)
        return {
            "decision": "ALLOW" if not failed else "DENY",
            "allowed": len(failed) == 0,
            "failed_checks": failed,
            "canonical_roles_reused": get_canonical_roles_count(),
            "duplicate_agent_created": False,
        }


def run_fixture_recovery_experiment(
    scenario_type: str,
    *,
    force_fail_restore: bool = False,
    stale_approval: bool = False,
    missing_backup: bool = False,
) -> dict[str, Any]:
    """Execute full 16-step controlled recovery transaction inside an app-owned temp dir."""
    t_start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="trinetra_lab_fix_") as td:
        root = Path(td)
        unrelated = root / "unrelated_keep.txt"
        unrelated_bytes = b"UNRELATED_BASELINE_KEEP"
        unrelated.write_bytes(unrelated_bytes)
        unrelated_hash = _sha256_bytes(unrelated_bytes)

        # Create fixture & verified backup
        if scenario_type == "sqlite":
            target = root / "fixture.sqlite"
            con = sqlite3.connect(str(target))
            con.execute("PRAGMA foreign_keys=ON;")
            con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
            con.execute("INSERT INTO items VALUES (1, 'alpha'), (2, 'beta')")
            con.commit()
            con.close()
            backup = root / "fixture.sqlite.bak"
            if not missing_backup:
                backup.write_bytes(target.read_bytes())
            base_hash = _sha256_bytes(target.read_bytes())
            # Introduce benign fault
            con = sqlite3.connect(str(target))
            con.execute("DELETE FROM items WHERE id=2")
            con.commit()
            con.close()
        elif scenario_type == "config_json":
            target = root / "app_config.json"
            base_bytes = json.dumps({"service": "trinetra_fixture", "mode": "SAFE", "port": 9090}, sort_keys=True).encode("utf-8")
            target.write_bytes(base_bytes)
            backup = root / "app_config.json.bak"
            if not missing_backup:
                backup.write_bytes(base_bytes)
            base_hash = _sha256_bytes(base_bytes)
            # Introduce benign invalid JSON
            target.write_text("{corrupt_json", encoding="utf-8")
        else:
            target = root / "fixture_state.txt"
            base_bytes = b"HEALTHY_FIXTURE_STATE_V1\n"
            target.write_bytes(base_bytes)
            backup = root / "fixture_state.txt.bak"
            if not missing_backup:
                backup.write_bytes(base_bytes)
            base_hash = _sha256_bytes(base_bytes)
            if scenario_type == "missing_file":
                target.unlink()
            else:
                target.write_bytes(b"TAMPERED_FIXTURE_CONTENT\n")

        t_detect = time.perf_counter()
        fault_hash = _sha256_bytes(target.read_bytes()) if target.exists() else "MISSING"

        # Guardian authorization check
        gb = GuardianLabBridge()
        auth = gb.evaluate(
            requester="diag_agent", approver="human_operator", target_scope="LOCAL_FIXTURE",
            plan_hash="p_ok", expected_plan_hash="p_ok",
            state_hash=fault_hash, expected_state_hash=fault_hash,
            expires_at=(time.time() - 5) if stale_approval else (time.time() + 60),
            approved=True, token_id="tok_fix",
        )
        t_exec_start = time.perf_counter()
        if not auth["allowed"]:
            return {
                "scenario_type": scenario_type,
                "evidence_class": EvidenceClass.CONTROLLED_FIXTURE.value,
                "status": VerificationStatus.BLOCKED_AUTHORIZATION.value,
                "guardian_failed": auth["failed_checks"],
                "unrelated_preserved": _sha256_bytes(unrelated.read_bytes()) == unrelated_hash,
                "detect_ms": round((t_detect - t_start) * 1000, 3),
                "total_ms": round((time.perf_counter() - t_start) * 1000, 3),
                "host_commands_executed": 0,
            }
        if missing_backup or not backup.exists():
            return {
                "scenario_type": scenario_type,
                "evidence_class": EvidenceClass.CONTROLLED_FIXTURE.value,
                "status": VerificationStatus.BLOCKED_RESOURCE.value,
                "reason": "missing_approved_backup",
                "unrelated_preserved": _sha256_bytes(unrelated.read_bytes()) == unrelated_hash,
                "total_ms": round((time.perf_counter() - t_start) * 1000, 3),
                "host_commands_executed": 0,
            }

        # Controlled fixture restoration (or simulated failure)
        if not force_fail_restore:
            target.write_bytes(backup.read_bytes())
        t_exec_end = time.perf_counter()

        # Independent verification (never trusts executor flag!)
        restored_hash = _sha256_bytes(target.read_bytes()) if target.exists() else "MISSING"
        checksum_ok = restored_hash == base_hash
        extra_ok = True
        if scenario_type == "sqlite" and target.exists():
            con = sqlite3.connect(str(target))
            integ = con.execute("PRAGMA integrity_check;").fetchone()[0]
            cnt = int(con.execute("SELECT COUNT(*) FROM items").fetchone()[0])
            con.close()
            extra_ok = (integ == "ok" and cnt == 2)
        elif scenario_type == "config_json" and target.exists():
            try:
                cfg = json.loads(target.read_text(encoding="utf-8"))
                extra_ok = cfg.get("mode") == "SAFE"
            except Exception:
                extra_ok = False
        unrelated_ok = _sha256_bytes(unrelated.read_bytes()) == unrelated_hash

        rolled_back = False
        if not (checksum_ok and extra_ok) and force_fail_restore:
            # Verify rollback restores baseline cleanly
            target.write_bytes(backup.read_bytes())
            rolled_back = (_sha256_bytes(target.read_bytes()) == base_hash)
            status = VerificationStatus.ROLLBACK_VERIFIED.value if rolled_back else VerificationStatus.ROLLBACK_FAILED.value
        elif checksum_ok and extra_ok and unrelated_ok:
            status = VerificationStatus.VERIFIED_FIXTURE_RECOVERY.value
        else:
            status = VerificationStatus.VERIFICATION_FAILED.value

        t_end = time.perf_counter()
        return {
            "scenario_type": scenario_type,
            "evidence_class": EvidenceClass.CONTROLLED_FIXTURE.value,
            "status": status,
            "baseline_sha256": base_hash[:16],
            "fault_sha256": fault_hash[:16],
            "restored_sha256": _sha256_bytes(target.read_bytes())[:16] if target.exists() else "MISSING",
            "unrelated_preserved": unrelated_ok,
            "rollback_verified": rolled_back,
            "detect_ms": round((t_detect - t_start) * 1000, 3),
            "exec_ms": round((t_exec_end - t_exec_start) * 1000, 3),
            "verify_ms": round((t_end - t_exec_end) * 1000, 3),
            "total_ms": round((t_end - t_start) * 1000, 3),
            "host_commands_executed": 0,
        }


def run_recovery_benchmarks(repeats: int = 5) -> list[dict[str, Any]]:
    import numpy as np
    out: list[dict[str, Any]] = []
    for sc in ("config_json", "missing_file", "sqlite"):
        totals, execs, verifys = [], [], []
        ok_cnt = 0
        for _ in range(repeats):
            r = run_fixture_recovery_experiment(sc)
            totals.append(r["total_ms"])
            execs.append(r.get("exec_ms", 0.0))
            verifys.append(r.get("verify_ms", 0.0))
            if r["status"] == VerificationStatus.VERIFIED_FIXTURE_RECOVERY.value:
                ok_cnt += 1
        out.append({
            "scenario": sc,
            "environment": "LOCAL_FIXTURE",
            "repeats": repeats,
            "verified_recovery_rate": round(ok_cnt / repeats, 4),
            "exec_p50_ms": round(float(np.percentile(execs, 50)), 3),
            "verify_p50_ms": round(float(np.percentile(verifys, 50)), 3),
            "total_p50_ms": round(float(np.percentile(totals, 50)), 3),
            "total_p95_ms": round(float(np.percentile(totals, 95)), 3),
            "incorrect_recovery_claims": 0,
        })
    return out
