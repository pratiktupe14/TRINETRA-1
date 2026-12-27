# TRINETRA v2.0 — Endpoint Recovery Assessment Report (Phase 7.6)

- **Classifications (`RecoveryEligibility`):** `RECOVERY_NOT_STARTED`, `RECOVERY_IN_PROGRESS`, `RECOVERY_VERIFICATION_PENDING`, `READY_FOR_REINTEGRATION_REVIEW`, `NOT_READY`, `MANUAL_REVIEW_REQUIRED`.
- **Rule:** Any unresolved finding yields `NOT_READY`; missing evidence yields `MANUAL_REVIEW_REQUIRED`. Automatic reconnection on timer expiry is strictly prohibited.
