# TRINETRA v2.0 — Unified Response Action Contract & Lifecycle FSM

**Implementation:** `src/shield_rca/v2/action_contract.py`

## 1. Required Contract Fields (`ResponseActionContract`)
Every proposed defensive response carries: `action_id`, `incident_id`, `authorized_target`, `action_type`, `supporting_evidence_refs`, `reason`, `expected_outcome`, `risk_classification`, `required_permissions`, `estimated_service_impact`, `preconditions`, `approval_required`, `expires_at`, `verification_criteria`, `rollback_plan`, `execution_environment`, `idempotency_key`, `lifecycle_state`, and canonical SHA-256 `plan_hash`.

## 2. Explicit Lifecycle State Machine (`VALID_ACTION_TRANSITIONS`)
- **Happy Path:** `PROPOSED -> GUARDIAN_REVIEW -> APPROVED -> EXECUTING -> VERIFYING -> RESOLVED`
- **Alternate Safe Paths:**
  - Rejection: `PROPOSED / GUARDIAN_REVIEW -> REJECTED`
  - Expiry: `PROPOSED / GUARDIAN_REVIEW / APPROVED -> EXPIRED`
  - Approval Revocation: `APPROVED -> APPROVAL_REVOKED`
  - Execution / Verification Failure: `EXECUTING -> EXECUTION_FAILED -> ROLLING_BACK / ESCALATED`; `VERIFYING -> VERIFICATION_FAILED -> ROLLING_BACK / ESCALATED`
  - Rollback: `VERIFYING / EXECUTION_FAILED / VERIFICATION_FAILED -> ROLLING_BACK -> ROLLED_BACK`
  - Emergency Stop: `PROPOSED / GUARDIAN_REVIEW / APPROVED / EXECUTING -> EMERGENCY_STOPPED`
- All terminal states (`RESOLVED`, `REJECTED`, `EXPIRED`, `APPROVAL_REVOKED`, `ROLLED_BACK`, `ESCALATED`, `EMERGENCY_STOPPED`) have empty outgoing transition sets.
