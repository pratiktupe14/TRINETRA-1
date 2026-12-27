# TRINETRA v2.0 — Service Failure Diagnosis Report (Phase 7.5)

- **Source:** Reuses Phase 7.1 read-only `collect_services()`.
- **Classification Enum (`ServiceFailureClass`):** `OBSERVED_SERVICE_FAILURE`, `SUSPECTED_DEPENDENCY_ISSUE`, `CONFIGURATION_MISMATCH`, `RESOURCE_RELATED_FAILURE`, `CONFIRMED_ROOT_CAUSE`, `UNKNOWN_CAUSE`.
- **Protection:** `PROTECTED_WINDOWS_SERVICES` (`windefend`, `mpssvc`, `sense`, `wscsvc`, `eventlog`, `rpcss`, `winmgmt`, `securityhealthservice`, `wdnisdrv`, `bfe`) are strictly blocked by `GuardianSystemRepairPolicy`.
- **Host Mutation:** Disabled (`host_mutation_allowed = false`).
