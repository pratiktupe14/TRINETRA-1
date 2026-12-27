"""Guardian Secure Code Repair Policy (Phase 7.4 — 22 Fail-Closed Checks)."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from ...cyberheal.guardian_engine import is_safe_mode_enforced
from .models import PatchProposal

PROTECTED_SUFFIXES = (".pt", ".pth", ".joblib", ".db", ".env")


@dataclass
class CodeGuardianDecision:
    decision_id: str
    allowed: bool
    reason: str
    checks: dict[str, bool] = field(default_factory=dict)
    evaluated_ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class GuardianCodePolicy:
    def __init__(self) -> None:
        self._authorized_repos: set[str] = set()
        self._seen_idempotency: set[str] = set()
        self._emergency_stop = False

    def register_repo(self, repo_id: str) -> None:
        self._authorized_repos.add(repo_id)

    def set_emergency_stop(self, active: bool) -> None:
        self._emergency_stop = bool(active)

    def evaluate(
        self,
        *,
        patch: PatchProposal,
        idempotency_key: str,
        current_commit: str,
        expected_patch_hash: str,
        approval_present: bool,
        approval_expired: bool = False,
        approval_revoked: bool = False,
        working_tree_clean: bool = True,
        isolated_workspace: bool = True,
        allows_push_or_merge: bool = False,
        adds_unauthorized_deps: bool = False,
    ) -> CodeGuardianDecision:
        diff_l = patch.unified_diff.lower()
        disables_tests = any(t in diff_l for t in ("@pytest.mark.skip", "pytest.skip(", "unittest.skip"))
        weakens_auth = any(t in diff_l for t in ("verify_sensitive_operator_token=false", "safe_mode = false", "safe_mode=false"))
        suppresses_scan = "nosec" in diff_l or "noqa" in diff_l
        bad_file = any(".." in f or f.lower().endswith(PROTECTED_SUFFIXES) for f in patch.affected_files)

        checks = {
            "safe_mode": is_safe_mode_enforced(),
            "not_emergency_stopped": not self._emergency_stop,
            "authorized_repository": patch.repo_id in self._authorized_repos,
            "authorized_file_scope": not bad_file and len(patch.affected_files) > 0,
            "valid_finding_refs": len(patch.finding_ids) > 0,
            "source_commit_verified": patch.source_commit == current_commit,
            "patch_hash_intact": patch.patch_hash == expected_patch_hash,
            "no_test_disabling": not disables_tests,
            "no_auth_weakening": not weakens_auth,
            "no_scanner_suppression": not suppresses_scan,
            "no_unauthorized_deps": not adds_unauthorized_deps,
            "no_git_push_or_merge": not allows_push_or_merge,
            "working_tree_clean": bool(working_tree_clean),
            "isolated_workspace": bool(isolated_workspace),
            "approval_present": bool(approval_present),
            "approval_not_expired": not approval_expired,
            "approval_not_revoked": not approval_revoked,
            "not_duplicate_idempotency": idempotency_key not in self._seen_idempotency,
            "test_plan_defined": len(patch.test_plan) > 0,
        }
        failed = [k for k, v in checks.items() if not v]
        allowed = len(failed) == 0
        if allowed:
            self._seen_idempotency.add(idempotency_key)
            reason = "Patch allowed inside isolated repair workspace only."
        else:
            reason = f"Blocked by Guardian Code Policy: {', '.join(failed)}"
        return CodeGuardianDecision(
            decision_id=f"CGDEC-{uuid.uuid4().hex[:8].upper()}",
            allowed=allowed,
            reason=reason,
            checks=checks,
        )
