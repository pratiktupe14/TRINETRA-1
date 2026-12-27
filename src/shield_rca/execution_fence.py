"""Execution Fencing & Cooperative Cancellation Registry for CyberHeal (Phase 6.7.2).

Prevents timed-out, cancelled, superseded, or post-restart agent threads from
mutating shared incident state, authorizing approvals, or committing executions.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any


TERMINAL_OR_HALTED_INCIDENT_STATUSES = frozenset({
    "RESOLVED",
    "ROLLED_BACK",
    "ROLLED_BACK_SIMULATED",
    "ROLLED_BACK_LAB_ISOLATED",
    "REJECTED",
    "REJECTED_BY_HUMAN",
    "BLOCKED_BY_GUARDIAN",
    "ESCALATED",
    "INTERRUPTED_BY_RESTART",
    "APPROVAL_EXPIRED",
})


class StaleExecutionError(RuntimeError):
    """Raised when a timed-out, cancelled, or superseded execution attempts to commit."""


@dataclass
class ExecutionLease:
    """Thread-safe cancellation & fencing lease bound to one agent attempt."""

    token: str
    incident_id: str
    step_order: int
    generation: int
    issued_at: float
    expires_at: float
    cancel_event: threading.Event = field(default_factory=threading.Event)
    cancelled: bool = False
    timed_out: bool = False
    committed: bool = False
    discarded: bool = False
    cancel_reason: str | None = None

    def is_expired(self, now: float | None = None) -> bool:
        return (now if now is not None else time.time()) > self.expires_at

    def is_active(self, now: float | None = None) -> bool:
        return (
            not self.cancelled
            and not self.timed_out
            and not self.discarded
            and not self.cancel_event.is_set()
            and not self.is_expired(now)
        )


class ExecutionFenceRegistry:
    """Process-local monotonic fencing & cooperative cancellation coordinator."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._leases: dict[str, ExecutionLease] = {}
        self._latest_gen: dict[tuple[str, int], int] = {}
        self._terminal_incidents: set[str] = set()
        self._discarded_events: list[dict[str, Any]] = []

    def clear_incident_fence(self, incident_id: str) -> None:
        """Clear terminal cache ONLY when explicitly creating a brand-new incident ID in tests."""
        with self._lock:
            self._terminal_incidents.discard(incident_id)

    def issue_lease(self, incident_id: str, step_order: int, timeout_s: float) -> ExecutionLease:
        """Issue a fresh monotonic execution lease for `(incident_id, step_order)`."""
        now = time.time()
        ttl = max(0.001, float(timeout_s))
        with self._lock:
            key = (incident_id, int(step_order))
            gen = self._latest_gen.get(key, 0) + 1
            self._latest_gen[key] = gen
            # Cancel any previous un-committed lease for the same step
            for old in self._leases.values():
                if old.incident_id == incident_id and old.step_order == int(step_order) and not old.committed:
                    old.cancelled = True
                    old.cancel_reason = "SUPERSEDED"
                    old.cancel_event.set()
            lease = ExecutionLease(
                token=f"FENCE-{uuid.uuid4().hex[:12].upper()}",
                incident_id=incident_id,
                step_order=int(step_order),
                generation=gen,
                issued_at=now,
                expires_at=now + ttl,
            )
            self._leases[lease.token] = lease
            if len(self._leases) > 4096:
                oldest_tokens = sorted(self._leases.items(), key=lambda kv: kv[1].issued_at)[:1024]
                for tok, _ in oldest_tokens:
                    self._leases.pop(tok, None)
            return lease

    def cancel(self, token: str | None, *, reason: str = "CANCELLED", timed_out: bool = False) -> None:
        """Signal cooperative cancellation and fence off future commits for this token."""
        if not token:
            return
        with self._lock:
            lease = self._leases.get(token)
            if not lease:
                return
            lease.cancelled = True
            if timed_out:
                lease.timed_out = True
            lease.cancel_reason = reason
            lease.cancel_event.set()

    def mark_incident_terminal(self, incident_id: str, status: str | None = None) -> None:
        """Fence all non-committed leases tied to a terminal or interrupted incident."""
        with self._lock:
            self._terminal_incidents.add(incident_id)
            for lease in self._leases.values():
                if lease.incident_id == incident_id and not lease.committed:
                    lease.cancelled = True
                    lease.cancel_reason = f"INCIDENT_TERMINAL:{status or 'DONE'}"
                    lease.cancel_event.set()

    def check_active(self, token: str | None) -> tuple[bool, str]:
        """Fast cooperative check callable inside long-running worker loops."""
        if not token:
            return True, "NO_FENCE"
        with self._lock:
            lease = self._leases.get(token)
            if lease is None:
                return False, "UNKNOWN_LEASE"
            if lease.incident_id in self._terminal_incidents:
                return False, "INCIDENT_TERMINAL"
            latest = self._latest_gen.get((lease.incident_id, lease.step_order), lease.generation)
            if lease.generation < latest:
                return False, "SUPERSEDED_GENERATION"
            if lease.timed_out:
                return False, "TIMED_OUT"
            if lease.cancelled or lease.cancel_event.is_set():
                return False, lease.cancel_reason or "CANCELLED"
            if lease.is_expired():
                lease.timed_out = True
                lease.cancel_event.set()
                return False, "LEASE_EXPIRED"
            return True, "ACTIVE"

    def validate_and_commit(
        self,
        token: str | None,
        incident_id: str,
        *,
        store: Any = None,
    ) -> tuple[bool, str]:
        """Atomically verify a lease can still commit, and consume it once."""
        if not token:
            return True, "UNFENCED"
        with self._lock:
            ok, reason = self.check_active(token)
            lease = self._leases.get(token)
            if not ok or lease is None:
                if lease is not None:
                    lease.discarded = True
                self._record_discarded(token, incident_id, reason)
                return False, reason
            if lease.committed:
                self._record_discarded(token, incident_id, "ALREADY_COMMITTED")
                return False, "ALREADY_COMMITTED"
            lease.committed = True
            return True, "COMMITTED"

    def _record_discarded(self, token: str, incident_id: str, reason: str) -> None:
        self._discarded_events.append({
            "token": token,
            "incident_id": incident_id,
            "reason": reason,
            "timestamp": time.time(),
        })
        if len(self._discarded_events) > 512:
            self._discarded_events = self._discarded_events[-256:]

    def get_discarded_events(self, incident_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if not incident_id:
                return list(self._discarded_events)
            return [e for e in self._discarded_events if e["incident_id"] == incident_id]


execution_fence = ExecutionFenceRegistry()
