# TRINETRA v2.0 — Pluggable Execution Adapter Design

**Implementation:** `src/shield_rca/v2/execution_adapters.py` (`build_default_adapter_registry()`)

## 1. Registered Adapter Interfaces (`8` Adapters, All `real_execution_enabled = False`)

| Adapter | Planned Phase | Allowed Typed Actions | Phase 7.0 Status |
|---|---|---|---|
| `windows_firewall` | `7.3` | `BLOCK_IP`, `FIREWALL_RULE_BLOCK`, `RATE_LIMIT_IP` | Read-only OS detection + simulation stub |
| `microsoft_defender` | `7.2` | `MALWARE_QUARANTINE` | Read-only discovery stub; never disables Defender |
| `managed_endpoint_isolation` | `7.6` | `ENDPOINT_ISOLATE`, `MONITOR_TELEMETRY` | Simulation only; physical isolation blocked |
| `file_integrity_service` | `7.1` | `MONITOR_TELEMETRY`, `CONFIG_ROLLBACK` | Read-only hashing available |
| `app_service_recovery` | `7.5` | `RESTART_SERVICE`, `QUARANTINE_SERVICE`, `APP_SERVICE_RECOVER` | Simulation only |
| `windows_os_repair` | `7.5` | `OS_REPAIR_CHECK` | Read-only stub; zero SFC/DISM execution |
| `git_source_patch` | `7.4` | `CODE_PATCH_PROPOSE` | Git availability detection; zero source edits |
| `verified_backup_restore` | `7.7` | `BACKUP_RESTORE`, `CONFIG_ROLLBACK` | Simulation only |

## 2. Fail-Closed Guarantees
- Zero arbitrary shell execution (`subprocess` commands forbidden inside base adapter).
- Unsupported actions or `execution_environment="HOST_RESTRICTED"` immediately return `execution_mode="REJECTED_FAIL_CLOSED"`, `success=False`.
- Read-only `discover_capabilities()` never performs state mutations.
