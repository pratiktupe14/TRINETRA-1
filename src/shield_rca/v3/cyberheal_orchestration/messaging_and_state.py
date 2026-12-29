"""Typed Message Bus (dedup, TTL, bounded queue, loop guard, DLQ) & 24-State Workflow Machine."""

from __future__ import annotations

import collections
import time
from typing import Any

from .agent_registry import AGENT_IDS
from .config import ALLOWED_WF_TRANSITIONS, WorkflowState
from .contracts import AgentMessage


class MessageBus:
    def __init__(self, *, max_queue: int = 1000, max_hops: int = 24) -> None:
        self.max_queue = max_queue
        self.max_hops = max_hops
        self._queue: collections.deque[AgentMessage] = collections.deque(maxlen=max_queue)
        self._seen_idem: set[str] = set()
        self.dead_letters: list[dict[str, Any]] = []
        self.history: list[dict[str, Any]] = []

    def publish(self, msg: AgentMessage, *, now: float | None = None) -> tuple[bool, str]:
        ts = time.time() if now is None else now
        if msg.sender_agent not in AGENT_IDS or msg.recipient_agent not in AGENT_IDS:
            self.dead_letters.append({"message_id": msg.message_id, "reason": "UNKNOWN_AGENT"})
            return False, "UNKNOWN_AGENT"
        if msg.sender_agent == msg.recipient_agent and msg.recipient_agent != "CommanderAgent":
            self.dead_letters.append({"message_id": msg.message_id, "reason": "SELF_LOOP_REJECTED"})
            return False, "SELF_LOOP_REJECTED"
        if msg.expires_at <= ts:
            self.dead_letters.append({"message_id": msg.message_id, "reason": "EXPIRED"})
            return False, "EXPIRED"
        if msg.idempotency_key in self._seen_idem:
            return False, "DUPLICATE_SKIPPED"
        wf_msgs = sum(1 for h in self.history if h["workflow_id"] == msg.workflow_id)
        if wf_msgs >= self.max_hops:
            self.dead_letters.append({"message_id": msg.message_id, "reason": "MAX_HOPS_LOOP_GUARD"})
            return False, "MAX_HOPS_LOOP_GUARD"
        self._seen_idem.add(msg.idempotency_key)
        self._queue.append(msg)
        self.history.append(msg.model_dump())
        return True, "ENQUEUED"


class WorkflowStateMachine:
    """Explicit 24-state workflow machine with optimistic concurrency control."""

    def __init__(self, workflow_id: str, initial_state: WorkflowState = WorkflowState.CREATED) -> None:
        self.workflow_id = workflow_id
        self.state = initial_state
        self.version = 1
        self.paused = False
        self.transitions: list[dict[str, Any]] = [
            {"from": None, "to": initial_state.value, "version": 1, "rationale": "initialized", "at": time.time()}
        ]

    def transition(self, target: WorkflowState, *, expected_version: int | None = None, rationale: str = "") -> int:
        if expected_version is not None and expected_version != self.version:
            raise RuntimeError(f"CONCURRENCY_CONFLICT: expected v{expected_version}, actual v{self.version}")
        if self.paused and target not in (WorkflowState.CANCELLED, WorkflowState.EXPIRED):
            raise ValueError("WORKFLOW_PAUSED: resume before transitioning")
        allowed = ALLOWED_WF_TRANSITIONS.get(self.state.value, frozenset())
        if target.value not in allowed:
            raise ValueError(f"INVALID_TRANSITION: {self.state.value} -> {target.value}")
        prev = self.state.value
        self.state = target
        self.version += 1
        self.transitions.append({"from": prev, "to": target.value, "version": self.version, "rationale": rationale, "at": time.time()})
        return self.version

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False
