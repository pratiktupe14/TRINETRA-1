# Rollback Validation (F07 & F19)

- `F07` tampered backup: SHA-256 mismatch blocked restore (`VERIFICATION_FAILED`, `rollback_required=True`).
- `F19` failed recovery: automatically reverted fixture runtime JSON to `1.0-good` (`ROLLED_BACK`, `rollback_success=True`).
