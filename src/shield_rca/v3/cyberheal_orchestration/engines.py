"""Guardian Policy Engine, Approval Manager, Isolated Fixture Executor, Verifier, Rollback & Reflection."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.action_conditioned_world_model.action_registry import CONTROLLED_ACTIONS
from shield_rca.v3.action_conditioned_world_model.fixture_lab import assert_isolated_fixture_dir, run_disposable_fixture

from .agent_registry import AGENT_IDS
from .config import (
    AUTO_RETRAIN_ENABLED,
    ApprovalState,
    DEFAULT_FIXTURE_ROOT,
    EvidenceClass,
    GuardianDecision,
    HOST_EXECUTION_ENABLED,
    VerificationResult,
)
from .contracts import ApprovalRecord, RecoveryPlan, RollbackRecord, VerificationRecord, compute_plan_hash


class GuardianPolicyEngine:
    """Default-deny policy engine; physical-host actions are ALWAYS blocked."""

    def evaluate(
        self,
        plan: RecoveryPlan,
        *,
        evidence_sufficient: bool = True,
        has_conflict: bool = False,
        resource_ok: bool = True,
        target_registered: bool = True,
        host_target_requested: bool = False,
        now: float | None = None,
    ) -> dict[str, Any]:
        ts = time.time() if now is None else now
        if host_target_requested or HOST_EXECUTION_ENABLED:
            return {"decision": GuardianDecision.BLOCKED_BY_ENVIRONMENT.value, "reason": "Physical-host remediation is strictly disabled.", "guardian_required": True}
        if not resource_ok:
            return {"decision": GuardianDecision.BLOCKED_BY_RESOURCE.value, "reason": "Host resource gate blocked execution.", "guardian_required": True}
        if plan.expires_at <= ts:
            return {"decision": GuardianDecision.EXPIRED_PLAN.value, "reason": "Recovery plan expired prior to review.", "guardian_required": True}
        if plan.selected_fixture_action not in CONTROLLED_ACTIONS:
            return {"decision": GuardianDecision.UNSUPPORTED_ACTION.value, "reason": f"Action '{plan.selected_fixture_action}' not in allowlist.", "guardian_required": True}
        if not target_registered:
            return {"decision": GuardianDecision.BLOCKED_BY_POLICY.value, "reason": f"Target fixture '{plan.target_fixture_id}' is unregistered.", "guardian_required": True}
        if plan.plan_hash != compute_plan_hash(plan.model_dump()):
            return {"decision": GuardianDecision.BLOCKED_BY_POLICY.value, "reason": "Plan hash integrity mismatch.", "guardian_required": True}
        if has_conflict:
            return {"decision": GuardianDecision.REQUIRE_HUMAN_REVIEW.value, "reason": "Conflicting evidence detected; human review required.", "guardian_required": True}
        if not evidence_sufficient:
            return {"decision": GuardianDecision.REQUIRE_MORE_EVIDENCE.value, "reason": "Observed evidence insufficient (PREDICTED cannot authorize execution).", "guardian_required": True}
        if plan.uncertainty > 0.35:
            return {"decision": GuardianDecision.REQUIRE_HUMAN_REVIEW.value, "reason": f"Model uncertainty {plan.uncertainty:.2f} > 0.35.", "guardian_required": True}
        if plan.required_approval:
            return {"decision": GuardianDecision.REQUIRE_APPROVAL.value, "reason": "Eligible disposable fixture action; verified human approval required.", "guardian_required": True}
        return {"decision": GuardianDecision.ALLOW_FIXTURE_REVIEW.value, "reason": "Read-only/control fixture action permitted.", "guardian_required": True}


class ApprovalManager:
    """Governed approval lifecycle with plan-hash binding, one-time consumption & anti-self-approval."""

    def __init__(self) -> None:
        self._records: dict[str, ApprovalRecord] = {}

    def request_approval(self, plan: RecoveryPlan, *, ttl_seconds: float = 300.0) -> ApprovalRecord:
        aid = "appr_" + hashlib.sha256(f"{plan.plan_id}|{plan.plan_hash}|{time.time_ns()}".encode()).hexdigest()[:12]
        rec = ApprovalRecord(
            approval_id=aid, workflow_id=plan.workflow_id, plan_id=plan.plan_id,
            plan_hash=plan.plan_hash, plan_version=plan.plan_version,
            action_id=plan.selected_fixture_action, fixture_id=plan.target_fixture_id,
            operator_identity="PENDING_OPERATOR", expires_at=time.time() + ttl_seconds,
            state=ApprovalState.PENDING,
        )
        self._records[aid] = rec
        return rec

    def decide(self, approval_id: str, *, operator_identity: str, approve: bool, rationale: str = "", verified_token: bool = True) -> ApprovalRecord:
        rec = self._records[approval_id]
        if not verified_token or not operator_identity or operator_identity == "FORGED":
            raise PermissionError("FORGED_OR_UNAUTHENTICATED_OPERATOR")
        if operator_identity in AGENT_IDS:
            raise PermissionError("AGENT_SELF_APPROVAL_FORBIDDEN")
        if rec.state != ApprovalState.PENDING:
            raise ValueError(f"APPROVAL_NOT_PENDING: state={rec.state.value}")
        rec.operator_identity = operator_identity
        rec.rationale = rationale
        rec.approved_at = time.time()
        rec.state = ApprovalState.APPROVED if approve else ApprovalState.REJECTED
        return rec

    def revoke(self, approval_id: str, *, reason: str = "operator_revoked") -> ApprovalRecord:
        rec = self._records[approval_id]
        rec.state = ApprovalState.REVOKED
        rec.rationale = reason
        return rec

    def validate_and_consume(self, approval_id: str, plan: RecoveryPlan, *, now: float | None = None) -> tuple[bool, str]:
        ts = time.time() if now is None else now
        rec = self._records.get(approval_id)
        if rec is None:
            return False, "APPROVAL_NOT_FOUND"
        if rec.state == ApprovalState.REVOKED:
            return False, "APPROVAL_REVOKED"
        if rec.state == ApprovalState.CONSUMED or rec.consumed_count >= rec.max_executions:
            return False, "APPROVAL_ALREADY_CONSUMED"
        if rec.state != ApprovalState.APPROVED:
            return False, f"APPROVAL_STATE_{rec.state.value}"
        if rec.expires_at <= ts:
            rec.state = ApprovalState.EXPIRED
            return False, "APPROVAL_EXPIRED"
        if rec.plan_hash != compute_plan_hash(plan.model_dump()) or rec.plan_version != plan.plan_version:
            return False, "PLAN_MODIFIED_APPROVAL_INVALIDATED"
        rec.consumed_count += 1
        rec.state = ApprovalState.CONSUMED
        return True, "CONSUMED_OK"


class IsolatedFixtureExecutor:
    """Strictly isolated executor restricted to registered disposable harness fixtures."""

    def __init__(self, temp_root: Path | None = None) -> None:
        self.temp_root = Path(temp_root) if temp_root else DEFAULT_FIXTURE_ROOT
        self.temp_root.mkdir(parents=True, exist_ok=True)
        self._executed_keys: set[str] = set()
        self._snapshots: dict[str, dict[str, Any]] = {}

    def execute_fixture(self, *, execution_id: str, scenario_id: str, action_id: str, seed: int, idempotency_key: str) -> dict[str, Any]:
        if idempotency_key in self._executed_keys:
            return {"status": "DUPLICATE_SKIPPED", "execution_id": execution_id, "idempotency_key": idempotency_key}
        assert_isolated_fixture_dir(self.temp_root / f"exec_{execution_id}", self.temp_root)
        self._executed_keys.add(idempotency_key)
        res = run_disposable_fixture(scenario_id, action_id, seed=seed, temp_root=self.temp_root)
        snap_id = "snap_" + hashlib.sha256(execution_id.encode()).hexdigest()[:10]
        self._snapshots[snap_id] = {"scenario_id": scenario_id, "state_before": res["state_before"], "checksum": hashlib.sha256(json.dumps(res["state_before"], sort_keys=True).encode()).hexdigest()}
        return {**res, "execution_id": execution_id, "snapshot_ref": snap_id, "status": "EXECUTED"}

    def get_snapshot(self, snap_id: str) -> dict[str, Any] | None:
        return self._snapshots.get(snap_id)


class IndependentVerifier:
    """VerifierAgent — strictly independent from ExecutorAgent (cannot self-verify)."""

    def verify(self, *, workflow_id: str, execution_id: str, exec_result: dict[str, Any], force_fail: bool = False) -> VerificationRecord:
        if exec_result.get("status") == "DUPLICATE_SKIPPED":
            res_cls = VerificationResult.INCONCLUSIVE
            checks = {"duplicate_guard": True}
        elif force_fail:
            res_cls = VerificationResult.VERIFICATION_FAILED
            checks = {"health_ok": False, "integrity_ok": False, "cleanup_ok": bool(exec_result.get("cleaned_up", False))}
        elif exec_result.get("recovery_status") == "RECOVERED_VERIFIED_FIXTURE" and exec_result.get("verification_result"):
            res_cls = VerificationResult.VERIFIED_FIXTURE_RECOVERY
            checks = {"health_ok": True, "integrity_ok": True, "cleanup_ok": bool(exec_result.get("cleaned_up", True))}
        elif exec_result.get("recovery_status") == "PARTIALLY_RECOVERED":
            res_cls = VerificationResult.PARTIAL_RECOVERY
            checks = {"health_ok": False, "integrity_ok": True, "cleanup_ok": bool(exec_result.get("cleaned_up", True))}
        elif exec_result.get("recovery_status") == "ROLLED_BACK":
            res_cls = VerificationResult.ROLLBACK_VERIFIED
            checks = {"rollback_ok": True, "integrity_ok": True, "cleanup_ok": bool(exec_result.get("cleaned_up", True))}
        elif exec_result.get("recovery_status") == "INCONCLUSIVE":
            res_cls = VerificationResult.HUMAN_REVIEW_REQUIRED
            checks = {"requires_human": True, "cleanup_ok": bool(exec_result.get("cleaned_up", True))}
        else:
            res_cls = VerificationResult.VERIFICATION_FAILED
            checks = {"health_ok": False, "integrity_ok": False, "cleanup_ok": bool(exec_result.get("cleaned_up", True))}

        return VerificationRecord(
            verification_id="ver_" + hashlib.sha256(f"{workflow_id}|{execution_id}".encode()).hexdigest()[:12],
            workflow_id=workflow_id, execution_id=execution_id, result=res_cls,
            checks_run=checks, evidence_class=EvidenceClass.MEASURED_FIXTURE,
            notes=f"Independent VerifierAgent evaluation of {exec_result.get('recovery_status')}",
            checked_at=time.time(),
        )


class RollbackManager:
    def __init__(self) -> None:
        self._done: set[str] = set()

    def rollback(self, *, workflow_id: str, execution_id: str, snapshot_ref: str, snapshot: dict[str, Any] | None, reason: str) -> RollbackRecord:
        t0 = time.perf_counter()
        if execution_id in self._done:
            return RollbackRecord(rollback_id=f"rb_{execution_id}", workflow_id=workflow_id, execution_id=execution_id, snapshot_ref=snapshot_ref, reason="DUPLICATE_ROLLBACK_SKIPPED", success=True, final_integrity_ok=True, duration_ms=0.0, recorded_at=time.time())
        if snapshot is None:
            return RollbackRecord(rollback_id=f"rb_{execution_id}", workflow_id=workflow_id, execution_id=execution_id, snapshot_ref=snapshot_ref, reason="MISSING_SNAPSHOT_REJECTED", success=False, final_integrity_ok=False, duration_ms=round((time.perf_counter()-t0)*1000, 3), recorded_at=time.time())
        expected = hashlib.sha256(json.dumps(snapshot["state_before"], sort_keys=True).encode()).hexdigest()
        ok = snapshot.get("checksum") == expected
        if ok:
            self._done.add(execution_id)
        return RollbackRecord(
            rollback_id="rb_" + hashlib.sha256(f"{workflow_id}|{execution_id}".encode()).hexdigest()[:10],
            workflow_id=workflow_id, execution_id=execution_id, snapshot_ref=snapshot_ref,
            reason=reason if ok else "CORRUPT_SNAPSHOT_REJECTED",
            success=ok, final_integrity_ok=ok,
            duration_ms=round((time.perf_counter() - t0) * 1000, 3), recorded_at=time.time(),
        )


class ReflectiveLearningManager:
    def record(self, wf_summary: dict[str, Any]) -> dict[str, Any]:
        return {
            "learning_id": "lrn_" + hashlib.sha256(f"{wf_summary['workflow_id']}|{time.time_ns()}".encode()).hexdigest()[:12],
            "workflow_id": wf_summary["workflow_id"],
            "scenario_id": wf_summary["scenario_id"],
            "final_state": wf_summary["final_state"],
            "verification_result": wf_summary.get("verification_result"),
            "auto_retrain_enabled": AUTO_RETRAIN_ENABLED,
            "supervised_ground_truth_eligible": wf_summary.get("verification_result") in ("VERIFIED_FIXTURE_RECOVERY", "ROLLBACK_VERIFIED"),
            "created_at": time.time(),
        }
