# Security Validation

- `SAFE_MODE=True`, `HOST_DISABLED`, `COLLECTION_DISABLED`, `ACCOUNT_MUTATION_ENABLED=False`, `PRODUCTION_PATCHING_DISABLED`, `PRODUCTION_PROMOTION_ENABLED=False`, `AUTO_RETRAIN_ENABLED=False`, `GUEST_EXECUTION_ENABLED=False`, `DESIGN_ONLY_DISABLED`.
- Loopback-only backend (`127.0.0.1`), per-launch CSPRNG token via private env var only, diagnostic redaction, traversal/reparse-point blocking, overwrite confirmation, restrictive Tauri CSP, zero privileged services, zero auto-boot persistence, zero personal credentials bundled.
