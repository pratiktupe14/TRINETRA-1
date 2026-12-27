# TRINETRA Phase 6.7.2 — Laboratory Executor Governance Report

**Date:** 2026-12-18  
**Component Scope:** `src/shield_rca/cyberheal/lab_executor.py` (`LabExecutionRequest`, `LabExecutionAdapter`), `src/shield_rca/cyberheal/guardian_engine.py` (`GuardianSafetyEngine`), `src/shield_rca/langgraph_core.py` (`AgentState`, `PlannerAgent`, `GuardianAgent`, `ExecutorAgent`)

---

## 1. Mandatory `LabExecutionRequest` Schema Controls

`LabExecutionAdapter.execute_lab_action(...)` rejects any untyped dictionary or freeform string. Every request must explicitly supply:

| Field | Enforcement Rule | Rejection Behavior |
|---|---|---|
| `lab_env_id` | Must match an active running `DisposableCyberLab` registered in `lab_registry`. Explicitly rejects `"PRODUCTION"`, `"PROD"`, `"HOST"`, `"SYSTEM"`. | `REJECTED_PREFLIGHT` |
| `authorized_target_id` | Must be in `lab.authorized_targets` (`lab-client-suspect`, `lab-client-legit`, `svc-lab-web`, `127.0.0.1`, etc.). External LAN/WAN IPs blocked. | `REJECTED_PREFLIGHT` |
| `incident_id` | Links execution & rollback receipts to persisted SQLite dossier & hash-chained audit events. | Audit linkage required |
| `plan_hash` | Immutable SHA-256 hash over canonical action plan; compared against approved `ApprovalRecord.plan_hash`. | `ValueError` on mismatch |
| `guardian_decision` | Must pass `approved_for_pipeline = True` including `lab_isolation_gate`, `experimental_model_gate`, `broad_action_scope`, `command_injection_guard`. | `PermissionError` |
| `approval_record` | Required when Guardian flags `approval_required = True`; verifies `status == "APPROVED"` and not `EXPIRED`/`REVOKED`. | `PermissionError` / `ValueError` |
| `expires_at` | Current timestamp compared against proposal expiration before mutating lab gateway state. | `ValueError` on expiry |
| `verification_criteria` | Expected HTTP status outcomes (`expected_suspect_status`, `expected_legit_status`, `expected_peer_status`) evaluated by `IndependentLabVerifier`. | Triggers rollback on mismatch |
| `rollback_instructions` | Paired snapshot restoration metadata; applied automatically on verification failure or via `/api/v1/incidents/{id}/rollback`. | Auto-rollback / operator rollback |
| `execution_token` | Verified against `ExecutionFenceRegistry.check_active(...)` before contacting `gw-lab-proxy`. | `REJECTED_PREFLIGHT` if stale/timed out |
| `idempotency_key` | Enforced against both in-memory receipt map and SQLite `response_executions`. | `REJECTED_PREFLIGHT` on duplicate |

---

## 2. Production Isolation & Anti-Command-Injection Enforcement

1. **Zero Arbitrary Agent Shell Commands:** Both `GuardianSafetyEngine` (`command_injection_guard`) and `LabExecutionAdapter` reject shell tokens (`;`, `&&`, `||`, `|`, `` ` ``, `$(`, `netsh`, `iptables`, `powershell`, `cmd.exe`, `/bin/sh`, `bash `).
2. **Scoped Policy Action Taxonomy:** Limited exclusively to predefined laboratory gateway verbs (`LAB_MONITOR_TELEMETRY`, `LAB_RATE_LIMIT_CLIENT`, `LAB_BLOCK_CLIENT`, `LAB_ISOLATE_SERVICE`, `LAB_RESTART_SERVICE` mapped safely from typed `ResponseProposal` plans).
3. **Host Safety Invariant:** `is_safe_mode_enforced()` is re-checked on every entry into `execute_lab_action` and `rollback_lab_action`.
