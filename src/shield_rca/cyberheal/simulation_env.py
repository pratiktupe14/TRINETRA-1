"""Isolated SAFE_MODE=True Response Simulation & Rollback Environment for CyberHeal Phase 4.2.

Operates exclusively on local in-memory simulation state and persistent SQLite
execution records. Never invokes OS firewalls, subprocesses, live sockets,
or real service restarts.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from .guardian_engine import (
    SUPPORTED_RESPONSE_ACTIONS,
    GuardianDecisionRecord,
    GuardianDecisionType,
    is_safe_mode_enforced,
)

logger = logging.getLogger(__name__)


@dataclass
class SimulationExecutionResult:
    execution_id: str
    proposal_id: str
    incident_id: str
    approval_id: str | None
    idempotency_key: str
    simulation_status: str  # "COMPLETED_SIMULATED" | "FAILED_SIMULATED" | "ROLLED_BACK_SIMULATED" | "ROLLBACK_FAILED" | "REJECTED_PREFLIGHT"
    simulated_action: str
    simulated_target: str
    state_before: dict[str, Any]
    state_after: dict[str, Any]
    expected_effect: str
    observed_simulation_effect: str
    rollback_state: dict[str, Any] | None = None
    rollback_eligible: bool = True
    rolled_back: bool = False
    error_info: str | None = None
    started_ts: float = field(default_factory=time.time)
    ended_ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SafeSimulationEnvironment:
    """Isolated virtual control plane holding simulated telemetry & containment states."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._monitored_hosts: dict[str, dict[str, Any]] = {}
        self._rate_limited_ips: dict[str, dict[str, Any]] = {}
        self._blocked_ips: dict[str, dict[str, Any]] = {}
        self._quarantined_services: dict[str, dict[str, Any]] = {}
        self._restarted_services: dict[str, dict[str, Any]] = {}
        self._execution_records: dict[str, SimulationExecutionResult] = {}

    def snapshot_target_state(self, target: str) -> dict[str, Any]:
        with self._lock:
            return {
                "target": target,
                "monitoring": dict(self._monitored_hosts.get(target, {"active": False, "hz": 1})),
                "rate_limit": dict(self._rate_limited_ips.get(target, {"active": False, "pps": None})),
                "blocked": dict(self._blocked_ips.get(target, {"active": False})),
                "quarantined": dict(self._quarantined_services.get(target, {"active": False, "segment": "default"})),
                "service_restarts": dict(self._restarted_services.get(target, {"restart_count": 0, "status": "RUNNING"})),
                "simulation_only": True,
                "real_os_mutated": False,
            }

    def execute_simulated_response(
        self,
        *,
        incident_id: str,
        proposal_id: str,
        action_type: str,
        target: str,
        guardian_decision: GuardianDecisionRecord | dict[str, Any] | None,
        approval_record: dict[str, Any] | None = None,
        proposal_hash: str | None = None,
        proposal_expires_ts: float | None = None,
        idempotency_key: str | None = None,
        db: Any = None,
        parameters: dict[str, Any] | None = None,
        simulate_failure: bool = False,
    ) -> SimulationExecutionResult:
        """Execute a strictly simulated defensive action after mandatory pre-flight checks."""
        start_t = time.time()
        norm_act = str(action_type or "").upper()
        exec_id = f"SIM-{uuid.uuid4().hex[:10].upper()}"
        idem = idempotency_key or f"{incident_id}:{proposal_id}:{norm_act}:{target}"

        # 1. SAFE_MODE, shell-injection prohibition, & Action validation
        if not is_safe_mode_enforced():
            raise RuntimeError("CRITICAL SAFETY BLOCK: Cannot run simulation while SAFE_MODE=False")
        cmd_tokens = (";", "&&", "||", "|", "`", "$(", "netsh", "iptables", "powershell", "cmd.exe", "/bin/sh", "bash ")
        haystack = f"{target} {json_dumps_safe(parameters)}".lower() if False else f"{target} {parameters or ''}".lower()
        if any(tok in haystack for tok in cmd_tokens):
            return SimulationExecutionResult(
                execution_id=exec_id,
                proposal_id=proposal_id,
                incident_id=incident_id,
                approval_id=(approval_record or {}).get("id"),
                idempotency_key=idem,
                simulation_status="REJECTED_PREFLIGHT",
                simulated_action=norm_act,
                simulated_target=target,
                state_before={},
                state_after={},
                expected_effect="N/A",
                observed_simulation_effect="Arbitrary command tokens prohibited inside simulation adapter",
                rollback_eligible=False,
                error_info="Command injection syntax rejected in SAFE_MODE simulator",
                started_ts=start_t,
                ended_ts=time.time(),
            )
        if norm_act not in SUPPORTED_RESPONSE_ACTIONS:
            return SimulationExecutionResult(
                execution_id=exec_id,
                proposal_id=proposal_id,
                incident_id=incident_id,
                approval_id=(approval_record or {}).get("id"),
                idempotency_key=idem,
                simulation_status="REJECTED_PREFLIGHT",
                simulated_action=norm_act,
                simulated_target=target,
                state_before={},
                state_after={},
                expected_effect="N/A",
                observed_simulation_effect="Unsupported action type rejected prior to simulation",
                rollback_eligible=False,
                error_info=f"Unsupported action type: {norm_act}",
                started_ts=start_t,
                ended_ts=time.time(),
            )

        # 2. Idempotency check (prevent duplicate simulated execution)
        if db is not None:
            prior = db.get_execution_by_idempotency_key(idem)
            if prior is not None:
                return SimulationExecutionResult(
                    execution_id=prior["execution_id"],
                    proposal_id=proposal_id,
                    incident_id=incident_id,
                    approval_id=prior.get("approval_id"),
                    idempotency_key=idem,
                    simulation_status="REJECTED_PREFLIGHT",
                    simulated_action=norm_act,
                    simulated_target=target,
                    state_before={},
                    state_after={},
                    expected_effect="Duplicate execution blocked",
                    observed_simulation_effect=f"Idempotency key '{idem}' already executed ({prior['execution_id']})",
                    rollback_eligible=False,
                    error_info=f"Duplicate simulation prevented for idempotency_key={idem}",
                    started_ts=start_t,
                    ended_ts=time.time(),
                )

        # 3. Guardian Authority check (never bypassed)
        if guardian_decision is None:
            raise PermissionError("Execution refused: Missing authoritative Guardian decision.")
        g_dict = guardian_decision.to_dict() if isinstance(guardian_decision, GuardianDecisionRecord) else dict(guardian_decision)
        if not g_dict.get("approved_for_pipeline", False):
            raise PermissionError(
                f"Execution refused by Guardian ({g_dict.get('final_decision')}): {g_dict.get('blocking_reason')}"
            )

        # 4. Proposal Expiry & Integrity check
        if proposal_expires_ts is not None and time.time() > float(proposal_expires_ts):
            raise ValueError(f"Execution refused: Proposal {proposal_id} expired at {proposal_expires_ts}")

        if g_dict.get("approval_required", True):
            if not approval_record:
                raise PermissionError("Execution refused: Human approval required but missing.")
            if approval_record.get("status") != "APPROVED":
                raise PermissionError(
                    f"Execution refused: Approval status is '{approval_record.get('status')}', expected APPROVED."
                )
            if approval_record.get("is_expired"):
                raise ValueError("Execution refused: Approval record expired.")
            if proposal_hash and approval_record.get("plan_hash") and proposal_hash != approval_record["plan_hash"]:
                raise ValueError("Execution refused: Proposal hash mismatch vs authorized approval.")

        # 5. Execute strictly in isolated virtual memory state
        params = dict(parameters or {})
        with self._lock:
            before_state = self.snapshot_target_state(target)
            if simulate_failure:
                res = SimulationExecutionResult(
                    execution_id=exec_id,
                    proposal_id=proposal_id,
                    incident_id=incident_id,
                    approval_id=(approval_record or {}).get("id"),
                    idempotency_key=idem,
                    simulation_status="FAILED_SIMULATED",
                    simulated_action=norm_act,
                    simulated_target=target,
                    state_before=before_state,
                    state_after=before_state,
                    expected_effect=f"Simulated {norm_act} on {target}",
                    observed_simulation_effect="Simulated handler failure injected; virtual state preserved unchanged",
                    rollback_eligible=False,
                    error_info="Simulated execution error injected by test/fixture",
                    started_ts=start_t,
                    ended_ts=time.time(),
                )
            else:
                expected, observed = self._apply_virtual_action(norm_act, target, params, start_t)
                after_state = self.snapshot_target_state(target)
                res = SimulationExecutionResult(
                    execution_id=exec_id,
                    proposal_id=proposal_id,
                    incident_id=incident_id,
                    approval_id=(approval_record or {}).get("id"),
                    idempotency_key=idem,
                    simulation_status="COMPLETED_SIMULATED",
                    simulated_action=norm_act,
                    simulated_target=target,
                    state_before=before_state,
                    state_after=after_state,
                    expected_effect=expected,
                    observed_simulation_effect=observed,
                    rollback_eligible=True,
                    rolled_back=False,
                    started_ts=start_t,
                    ended_ts=time.time(),
                )
            self._execution_records[exec_id] = res

        if db is not None:
            db.save_response_execution({
                "execution_id": res.execution_id,
                "proposal_id": res.proposal_id,
                "incident_id": res.incident_id,
                "approval_id": res.approval_id,
                "idempotency_key": res.idempotency_key,
                "simulation_status": res.simulation_status,
                "simulated_action": res.simulated_action,
                "simulated_target": res.simulated_target,
                "state_before": res.state_before,
                "state_after": res.state_after,
                "rollback_state": res.rollback_state,
                "started_ts": res.started_ts,
                "ended_ts": res.ended_ts,
                "execution_outcome": res.observed_simulation_effect,
                "error_info": res.error_info,
                "rollback_eligible": res.rollback_eligible,
                "rolled_back": res.rolled_back,
            })
        return res

    def _apply_virtual_action(
        self,
        action_type: str,
        target: str,
        params: dict[str, Any],
        now: float,
    ) -> tuple[str, str]:
        if action_type == "MONITOR_TELEMETRY":
            self._monitored_hosts[target] = {"active": True, "hz": int(params.get("hz", 100)), "since": now}
            return (
                f"Elevate simulated telemetry capture to 100Hz for {target}",
                f"(SIMULATED) Virtual telemetry sensor set to 100Hz on {target}",
            )
        if action_type == "RATE_LIMIT_IP":
            pps = int(params.get("rate_limit_pps", 1000))
            self._rate_limited_ips[target] = {"active": True, "pps": pps, "since": now}
            return (
                f"Throttle simulated ingress/egress traffic for {target} to {pps} pps",
                f"(SIMULATED) Virtual traffic shaper limiting {target} to {pps} pps",
            )
        if action_type == "BLOCK_IP":
            self._blocked_ips[target] = {"active": True, "since": now, "rule": f"SIM_DROP_{target}"}
            return (
                f"Drop simulated traffic to/from {target} in isolated policy table",
                f"(SIMULATED) Added {target} to isolated virtual firewall drop table (zero OS rules changed)",
            )
        if action_type == "QUARANTINE_SERVICE":
            seg = str(params.get("sandbox_vlan", "vlan-quarantine-999"))
            self._quarantined_services[target] = {"active": True, "segment": seg, "since": now}
            return (
                f"Isolate simulated service {target} into quarantine segment {seg}",
                f"(SIMULATED) Virtual service {target} moved to sandbox segment {seg}",
            )
        if action_type == "RESTART_SERVICE":
            prev_cnt = int(self._restarted_services.get(target, {}).get("restart_count", 0))
            self._restarted_services[target] = {"restart_count": prev_cnt + 1, "status": "RUNNING", "last_restart": now}
            return (
                f"Perform graceful simulated service cycle on {target}",
                f"(SIMULATED) Virtual service {target} restarted cleanly (#{prev_cnt + 1})",
            )
        raise ValueError(f"Unsupported action {action_type}")

    def execute_simulated_rollback(
        self,
        execution_id: str,
        *,
        reason: str = "Operator requested simulated rollback",
        actor: str = "SOC_Operator",
        db: Any = None,
        simulate_failure: bool = False,
    ) -> dict[str, Any]:
        """Restore virtual target state back to `state_before` cleanly without OS mutations."""
        if not is_safe_mode_enforced():
            raise RuntimeError("CRITICAL SAFETY BLOCK: Rollback requires SAFE_MODE=True")

        with self._lock:
            rec = self._execution_records.get(execution_id)
            target: str
            before_state: dict[str, Any]
            action_type: str
            incident_id: str

            if rec is not None:
                if not rec.rollback_eligible or rec.rolled_back:
                    raise ValueError(f"Execution {execution_id} is not eligible for rollback (rolled_back={rec.rolled_back})")
                target = rec.simulated_target
                before_state = dict(rec.state_before)
                action_type = rec.simulated_action
                incident_id = rec.incident_id
            elif db is not None:
                row = db.query_one("SELECT * FROM response_executions WHERE execution_id = ?;", (execution_id,))
                if not row:
                    raise KeyError(f"Execution {execution_id} not found")
                if row["rolled_back"] or not row["rollback_eligible"]:
                    raise ValueError(f"Execution {execution_id} is not eligible for rollback")
                import json as _json
                target = row["simulated_target"]
                before_state = _json.loads(row.get("state_before_json") or "{}")
                action_type = row["simulated_action"]
                incident_id = row["incident_id"]
            else:
                raise KeyError(f"Execution {execution_id} not found")

            if simulate_failure:
                if rec is not None:
                    rec.simulation_status = "ROLLBACK_FAILED"
                    rec.error_info = f"Simulated rollback failed: {reason}"
                if db is not None:
                    db.save_response_execution({
                        "execution_id": execution_id,
                        "proposal_id": rec.proposal_id if rec else None,
                        "incident_id": incident_id,
                        "approval_id": rec.approval_id if rec else None,
                        "idempotency_key": rec.idempotency_key if rec else None,
                        "simulation_status": "ROLLBACK_FAILED",
                        "simulated_action": action_type,
                        "simulated_target": target,
                        "state_before": before_state,
                        "state_after": rec.state_after if rec else {},
                        "rollback_state": {"status": "FAILED", "reason": reason},
                        "started_ts": rec.started_ts if rec else time.time(),
                        "ended_ts": time.time(),
                        "execution_outcome": f"Rollback failed: {reason}",
                        "error_info": f"Simulated rollback error: {reason}",
                        "rollback_eligible": True,
                        "rolled_back": False,
                    })
                return {
                    "execution_id": execution_id,
                    "incident_id": incident_id,
                    "status": "ROLLBACK_FAILED",
                    "rolled_back": False,
                    "error": f"Simulated rollback failure for {target}: {reason}",
                }

            # Restore virtual simulation tables from before_state
            mon = before_state.get("monitoring") or {"active": False, "hz": 1}
            if mon.get("active"):
                self._monitored_hosts[target] = mon
            else:
                self._monitored_hosts.pop(target, None)

            rl = before_state.get("rate_limit") or {"active": False}
            if rl.get("active"):
                self._rate_limited_ips[target] = rl
            else:
                self._rate_limited_ips.pop(target, None)

            blk = before_state.get("blocked") or {"active": False}
            if blk.get("active"):
                self._blocked_ips[target] = blk
            else:
                self._blocked_ips.pop(target, None)

            quar = before_state.get("quarantined") or {"active": False}
            if quar.get("active"):
                self._quarantined_services[target] = quar
            else:
                self._quarantined_services.pop(target, None)

            restored_snapshot = self.snapshot_target_state(target)
            if rec is not None:
                rec.rolled_back = True
                rec.simulation_status = "ROLLED_BACK_SIMULATED"
                rec.rollback_state = restored_snapshot

            if db is not None:
                db.save_response_execution({
                    "execution_id": execution_id,
                    "proposal_id": rec.proposal_id if rec else None,
                    "incident_id": incident_id,
                    "approval_id": rec.approval_id if rec else None,
                    "idempotency_key": rec.idempotency_key if rec else None,
                    "simulation_status": "ROLLED_BACK_SIMULATED",
                    "simulated_action": action_type,
                    "simulated_target": target,
                    "state_before": before_state,
                    "state_after": rec.state_after if rec else restored_snapshot,
                    "rollback_state": restored_snapshot,
                    "started_ts": rec.started_ts if rec else time.time(),
                    "ended_ts": time.time(),
                    "execution_outcome": f"Simulated rollback verified by {actor}: {reason}",
                    "error_info": None,
                    "rollback_eligible": False,
                    "rolled_back": True,
                })
                db.append_audit_event(
                    incident_id=incident_id,
                    event_category="SIMULATED_ROLLBACK_COMPLETED",
                    actor_or_component=actor,
                    payload={"execution_id": execution_id, "target": target, "action": action_type, "reason": reason},
                )

            return {
                "execution_id": execution_id,
                "incident_id": incident_id,
                "status": "ROLLED_BACK_SIMULATED",
                "rolled_back": True,
                "restored_state": restored_snapshot,
                "reason": reason,
            }


# Global isolated simulation singleton
safe_simulation_env = SafeSimulationEnvironment()
