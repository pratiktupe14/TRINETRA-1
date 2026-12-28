"""Explicit job lifecycle state machine for TRINETRA v3.0 Phase 9.0E workers."""

from __future__ import annotations

from enum import Enum


class JobState(str, Enum):
    CREATED = "CREATED"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    PAUSE_REQUESTED = "PAUSE_REQUESTED"
    PAUSED = "PAUSED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCELLED = "CANCELLED"
    VALIDATING = "VALIDATING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    RESOURCE_BLOCKED = "RESOURCE_BLOCKED"


TERMINAL_STATES: frozenset[JobState] = frozenset(
    {JobState.COMPLETED, JobState.CANCELLED, JobState.FAILED}
)

ALLOWED_TRANSITIONS: dict[JobState, frozenset[JobState]] = {
    JobState.CREATED: frozenset({JobState.QUEUED, JobState.RESOURCE_BLOCKED, JobState.CANCELLED, JobState.FAILED}),
    JobState.QUEUED: frozenset({JobState.RUNNING, JobState.PAUSE_REQUESTED, JobState.PAUSED, JobState.CANCEL_REQUESTED, JobState.CANCELLED, JobState.RESOURCE_BLOCKED, JobState.FAILED}),
    JobState.RUNNING: frozenset({JobState.VALIDATING, JobState.PAUSE_REQUESTED, JobState.PAUSED, JobState.CANCEL_REQUESTED, JobState.CANCELLED, JobState.RESOURCE_BLOCKED, JobState.FAILED, JobState.QUEUED}),
    JobState.PAUSE_REQUESTED: frozenset({JobState.PAUSED, JobState.CANCEL_REQUESTED, JobState.CANCELLED, JobState.FAILED, JobState.VALIDATING}),
    JobState.PAUSED: frozenset({JobState.QUEUED, JobState.RUNNING, JobState.CANCEL_REQUESTED, JobState.CANCELLED, JobState.RESOURCE_BLOCKED, JobState.FAILED}),
    JobState.CANCEL_REQUESTED: frozenset({JobState.CANCELLED, JobState.FAILED}),
    JobState.VALIDATING: frozenset({JobState.COMPLETED, JobState.FAILED, JobState.CANCEL_REQUESTED, JobState.CANCELLED}),
    JobState.RESOURCE_BLOCKED: frozenset({JobState.QUEUED, JobState.RUNNING, JobState.CANCELLED, JobState.FAILED}),
    JobState.COMPLETED: frozenset(),
    JobState.CANCELLED: frozenset(),
    JobState.FAILED: frozenset({JobState.QUEUED}),  # explicit retry only
}


class InvalidJobTransitionError(ValueError):
    """Raised when an invalid job lifecycle state transition is attempted."""


def validate_transition(current: str | JobState, target: str | JobState) -> JobState:
    cur = JobState(current)
    tgt = JobState(target)
    if tgt not in ALLOWED_TRANSITIONS.get(cur, frozenset()):
        raise InvalidJobTransitionError(f"Invalid job transition: {cur.value} -> {tgt.value}")
    return tgt
