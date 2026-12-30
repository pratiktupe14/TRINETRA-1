# Remaining Limitations

1. Windows/Ubuntu guest validation remains `GUEST_UNAVAILABLE` (`VM_PROVIDER_UNAVAILABLE`, missing ISOs, constrained RAM/C:).
2. Full GPU neural training remains `BLOCKED_RESOURCE` (`C: < 15 GB` gate).
3. `0` real-world operational interventions (`INSUFFICIENT_INTERVENTION_EVIDENCE`).
4. PostgreSQL, Redis, pgvector, and S3 remain unconfigured.
5. Only 22 recent pages re-verified interactively in Playwright across P9.17–9.19; earlier 318 pages audited statically.
