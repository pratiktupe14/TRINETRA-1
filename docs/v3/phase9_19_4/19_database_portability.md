# Phase 9.19.4 — 19 Database and Data Portability

## Frozen DB Path Leak Fix (Phase 9.19.4 Remediation)
In Phase 9.19.3.1, launching `TRINETRA.exe --smoke-with-backend` caused `_internal\artifacts\incidents\cyberheal.db` and `_internal\artifacts\shadow_intelligence\shadow_telemetry.db` to be created inside the read-only PyInstaller bundle directory because:
1. `src/shield_rca/incident_approval_store.py` executed `ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)` at module import time.
2. `ManagedBackend._build_env()` set `TRINETRA_DATA_ROOT` without setting `TRINETRA_DB_PATH`, `TRINETRA_LEGACY_DB_PATH`, `TRINETRA_INCIDENT_STORE_JSON`, `TRINETRA_SHADOW_DB_PATH`, `TRINETRA_RLM_PATH`, `TRINETRA_PIPELINE_STATE_PATH`, and `TRINETRA_OPERATOR_TOKEN_PATH`.

**Fixed in Phase 9.19.4:**
- Removed import-time `mkdir` from `src/shield_rca/incident_approval_store.py`.
- Configured `ManagedBackend._build_env()` to direct all 7 writable runtime paths strictly into `TRINETRA_DATA_ROOT\{databases,config,temp}\`, using `cyberheal_desktop.db` (never colliding with developer `cyberheal.db`).
- Verified by `test_backend_manager_isolates_all_writable_db_envs` (PASS).

## Hardcoded `D:\TRINETRA` Path Inventory
Full machine-readable listing: `docs/v3/phase9_19_4/hardcoded_d_paths.json`
- **Total occurrences across `configs/` and `src/shield_rca/`:** `113` references across **`54`** Python files.
- **Highest concentration files:**
  1. `src/shield_rca/v3/validation_lab/config.py` (11)
  2. `src/shield_rca/v3/incident_intelligence/domain_bridges.py` (10)
  3. `src/shield_rca/v3/model_governance/registry_and_lineage.py` (5)
  4. `configs/api/shadow_routes.py` (4)
  5. `configs/api/v3_model_governance_routes.py` (4)
  6. `configs/api/v3_predictive_world_model_routes.py` (4)
  7. `src/shield_rca/v3/model_governance/config.py` (4)

Most v3 configs already guard fallback paths cleanly via `os.environ.get(...)` / `Path.exists()`, so the desktop runtime operates without `D:\TRINETRA`, though full removal of all 113 legacy dev fallback literals remains recommended before GA (`REMAINING_BLOCKER`).

## Preservation Guarantees
- First-run database (`trinetra_desktop_state.sqlite`) initializes empty with zero synthetic incidents.
- Developer operational `cyberheal.db` is never copied, bundled, or auto-migrated.
- User data under `%LOCALAPPDATA%\TRINETRA\` survives uninstall and upgrade.
