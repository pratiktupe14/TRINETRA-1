# Security & Privacy Audit

- Caught and removed accidentally bundled `configs/artifacts/` (`cyberheal.db`, `shadow_telemetry.db`) and runtime `_internal/artifacts/` **before** building the ZIP/installer.
- Final distribution scan: **`REMAINING_SENSITIVE_FILES = 0`**, **`REMAINING_PSYCOPG = 0`**, `scapy = 0`, `pytest = 0`, `playwright = 0`, `best_model.pt = 0`.
- Per-launch CSPRNG token never exposed in diagnostics (`token_exposed_in_diagnostics: false`).
- `SAFE_MODE=True`, `HOST_DISABLED`, `COLLECTION_DISABLED`, `ACCOUNT_MUTATION_ENABLED=False`, `PRODUCTION_PATCHING_DISABLED`, `PRODUCTION_PROMOTION_ENABLED=False`, `AUTO_RETRAIN_ENABLED=False`, `GUEST_EXECUTION_ENABLED=False`, `DESIGN_ONLY_DISABLED`.
- Signing status: **`UNSIGNED_RESEARCH_PREVIEW`**.
