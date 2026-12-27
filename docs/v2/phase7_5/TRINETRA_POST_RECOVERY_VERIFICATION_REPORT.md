# TRINETRA v2.0 — Post-Recovery Verification Report (Phase 7.5)

Independent verification classifications (`VerificationStatus`):
`VERIFIED_RECOVERED`, `PARTIALLY_RECOVERED`, `FAILED_VERIFICATION`, `RECURRING_FAILURE`, `ROLLBACK_REQUIRED`, `INSUFFICIENT_EVIDENCE`, `MANUAL_RECOVERY_REQUIRED`.

- **Exp A (Restart Recovery):** Requires live HTTP `200` on `/health` **and** matching `ownership_token`.
- **Exp B (Config Restore):** Requires valid JSON parse and equality with baseline config.
- **Exp C (File Restore):** Requires SHA-256 equality with trusted baseline manifest hash.
- **Exp D (Verification Failure):** Returns `ROLLBACK_REQUIRED` while preserving unrelated files (`DO_NOT_TOUCH`).
- **Simulation:** Explicitly returns `INSUFFICIENT_EVIDENCE` (never falsely marked `VERIFIED_RECOVERED`).
