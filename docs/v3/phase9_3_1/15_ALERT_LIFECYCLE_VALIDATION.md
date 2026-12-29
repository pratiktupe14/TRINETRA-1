# Alert Lifecycle & Suppression Governance Validation

- **Full 11 states supported:** `NEW`, `TRIAGED`, `UNDER_REVIEW`, `ACKNOWLEDGED`, `CONFIRMED_BY_REVIEW`, `FALSE_POSITIVE`, `BENIGN_EXPECTED`, `DUPLICATE`, `SUPPRESSED`, `RESOLVED`, `CLOSED`.
- **Mandatory rationale** enforced on every transition; append-only audit rows in `alert_transitions`.
- **Suppression expiry & revocation** enforced in `alert_manager.matches_suppression()`.
- **Verified by:** `test_full_10_state_alert_lifecycle_and_suppression_expiry` (PASS).
