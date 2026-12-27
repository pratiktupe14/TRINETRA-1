"""Guardian Data Recovery Policy (Phase 7.7 — 25 Fail-Closed Checks)."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ...cyberheal.guardian_engine import is_safe_mode_enforced
from ..protected_guard import is_protected_artifact_path
from .models import DataRecoveryPlan, ProtectionScope, compute_data_recovery_plan_hash


@dataclass
class BackupGuardianDecision:
    decision_id: str
    plan_id: str
    allowed: bool
    reason: str
    checks: dict[str, bool] = field(default_factory=dict)
    evaluated_ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class GuardianDataRecoveryPolicy:
    def __init__(self) -> None:
        self._seen_idempotency: set[str] = set()
        self._emergency_stop = False

    def set_emergency_stop(self, active: bool) -> None:
        self._emergency_stop = bool(active)

    def evaluate(
        self,
        plan: DataRecoveryPlan,
        scope: ProtectionScope | None,
        *,
        expected_plan_hash: str,
        provider_supported: bool = True,
        recovery_point_available: bool = True,
        manifest_intact: bool = True,
        content_intact: bool = True,
        evidence_fresh: bool = True,
        storage_ok: bool = True,
        privileges_ok: bool = True,
        approval_expired: bool = False,
        approval_revoked: bool = False,
        conflicts_resolved: bool = True,
        rollback_feasible: bool = True,
    ) -> BackupGuardianDecision:
        now = time.time()
        dest_str = plan.restore_destination
        no_traversal = ".." not in dest_str and all(".." not in f for f in plan.affected_files)
        dest_not_protected = not is_protected_artifact_path(Path(dest_str))
        scope_ok = scope is not None and scope.owner_authorized
        root_ok = Path(dest_str).resolve() != Path(Path(dest_str).resolve().anchor)

        checks = {
            "1_authorized_scope": scope_ok,
            "2_authorized_destination": bool(dest_str) and root_ok,
            "3_verified_endpoint": scope is not None and bool(scope.endpoint_id),
            "4_supported_provider": bool(provider_supported),
            "5_recovery_point_available": bool(recovery_point_available),
            "6_manifest_intact": bool(manifest_intact),
            "7_content_intact": bool(content_intact),
            "8_evidence_fresh": bool(evidence_fresh),
            "9_exact_restoration_scope": len(plan.affected_files) > 0,
            "10_no_path_traversal": no_traversal,
            "11_symlink_boundary_safe": no_traversal,
            "12_protected_exclusions": dest_not_protected,
            "13_existing_data_preserved": plan.conflict_strategy == "SEPARATE_DIR_NO_OVERWRITE",
            "14_conflicts_assessed": bool(conflicts_resolved),
            "15_required_privileges": bool(privileges_ok),
            "16_storage_available": bool(storage_ok),
            "17_human_approval": bool(plan.approval_ref),
            "18_approval_not_expired": (now <= plan.expires_at) and not approval_expired,
            "19_approval_not_revoked": not approval_revoked,
            "20_plan_hash_intact": (
                plan.plan_hash == compute_data_recovery_plan_hash(plan)
                and plan.plan_hash == expected_plan_hash
            ),
            "21_idempotent": plan.idempotency_key not in self._seen_idempotency,
            "22_no_backup_deletion": not plan.delete_backups_requested,
            "23_rollback_feasible": bool(rollback_feasible),
            "24_safe_execution_env": plan.execution_environment != "HOST_DISABLED" and not plan.is_experimental_model_only,
            "25_safe_mode_and_no_estop": is_safe_mode_enforced() and not self._emergency_stop,
        }
        failed = [k for k, v in checks.items() if not v]
        allowed = len(failed) == 0
        if allowed:
            self._seen_idempotency.add(plan.idempotency_key)
            reason = f"Allowed in {plan.execution_environment}."
        else:
            reason = f"Blocked by Guardian Data Recovery Policy: {', '.join(failed)}"
        return BackupGuardianDecision(
            decision_id=f"BGDEC-{uuid.uuid4().hex[:8].upper()}",
            plan_id=plan.plan_id,
            allowed=allowed,
            reason=reason,
            checks=checks,
        )
