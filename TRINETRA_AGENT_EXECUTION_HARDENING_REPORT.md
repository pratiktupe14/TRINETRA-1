# TRINETRA Phase 6.7.2 — Agent Execution Hardening & Timeout Fencing Report

**Date:** 2026-12-18  
**Component Scope:** `src/shield_rca/execution_fence.py`, `src/shield_rca/agent_orchestrator.py`, `src/shield_rca/langgraph_core.py`

---

## 1. Vulnerability Identified in Previous Timeout Wrapper

Prior to Phase 6.7.2, `CommanderAgent._run_agent_tracked(...)` invoked `with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:`. Two concurrency risks existed when an agent worker thread stalled beyond `eff_timeout`:
1. **`ThreadPoolExecutor.__exit__` Blocking:** Context-manager exit implicitly invokes `pool.shutdown(wait=True)`, stalling the asyncio caller until the hung thread terminated.
2. **Mutable Shared State & Late Commit Risk:** Passing a mutable live reference to `AgentState` allowed a slow worker thread waking up late to mutate caller state or write post-timeout updates.

---

## 2. Phase 6.7.2 Execution Fencing Controls Implemented

### 2.1 `ExecutionFenceRegistry` (`src/shield_rca/execution_fence.py`)
- **`issue_lease(incident_id, step_order, timeout_s)`:** Generates a unique `FENCE-<hex>` token, increments a monotonic `generation` counter for `(incident_id, step_order)`, supersedes any older un-committed lease, attaches a `threading.Event` cancellation token, and records `expires_at`.
- **`cancel(token, reason, timed_out)`:** Signals cooperative cancellation immediately on timeout/failure.
- **`mark_incident_terminal(incident_id, status)`:** Permanently fences off late/cancelled work once an incident reaches `RESOLVED`, `ROLLED_BACK_*`, `REJECTED`, `BLOCKED_BY_GUARDIAN`, `ESCALATED`, or `INTERRUPTED_BY_RESTART`.
- **`validate_and_commit(token, incident_id)`:** Atomically checks active status and consumes a lease once under a re-entrant lock, logging discarded attempts in `agent_executions` as `STALE_DISCARDED`.

### 2.2 Non-Blocking Pool Shutdown & Deep-Copy State Isolation (`src/shield_rca/agent_orchestrator.py`)
- Worker threads receive `state.model_copy(deep=True)` stamped with `execution_token = lease.token` so late worker mutations cannot corrupt the caller's live `AgentState`.
- On `concurrent.futures.TimeoutError`: calls `execution_fence.cancel(..., timed_out=True)`, calls `execution_fence.mark_incident_terminal(...)`, calls `pool.shutdown(wait=False, cancel_futures=True)` (immediate non-blocking return), records `TIMEOUT` in SQLite, transitions incident fail-closed to `ESCALATED`, resets `agent_timeout_s = None`, and runs `ScribeAgent` audit closure without reaching planning or execution.

---

## 3. Verified Timeout & Stale-Result Test Evidence

- `tests/test_phase6_7_2_lab_validation.py::test_execution_fence_timeout_discards_late_state_and_commits_nothing`: **PASSED**. Forced a hung `_HungCausorAgent` to sleep past the `0.15s` timeout (`0.40s` sleep), verified immediate fail-closed escalation (`ESCALATED`), waited via `threading.Event` until the hung thread woke up (`WORKER_WOKE_AFTER_TIMEOUT`), and confirmed zero late state mutations, zero `ExecutorAgent` execution rows, and `TIMEOUT` recorded in SQLite.
- Scenario H confirmed interrupted in-flight incidents transition to `INTERRUPTED_BY_RESTART` on store reload and cannot re-run completed actions.
