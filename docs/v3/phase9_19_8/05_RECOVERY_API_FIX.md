# Phase 9.19.8 — 05 Application Recovery API Fix (`DEF-9197-02`)

- **Exact root cause:** `src/shield_rca/v3/application_recovery/fixture_executors.py:92` ran `subprocess.check_output([sys.executable, str(app_py)])`. Inside frozen `TRINETRA.exe`, `sys.executable` IS `TRINETRA.exe`, causing recursive CLI error (`unrecognized arguments: app.py`, exit code `2`) → unhandled `HTTP 500`.
- **Fix applied:** Execute `app_py` in-process via `runpy.run_path` + `contextlib.redirect_stdout` when `getattr(sys, 'frozen', False)` is `True`; isolate `TRINETRA_AR_DB_PATH`, `TRINETRA_EXPORT_ROOT`, and `TRINETRA_TEMP_ROOT` inside `data_root`; wrap `reconcile_ar01_ar40()` in `ar_reconciliation()` to return sanitized `HTTP 503 RECOVERY_FIXTURE_UNAVAILABLE` (zero internal paths/tracebacks) on unexpected errors.
- **Live verification inside fresh Phase 9.19.8 frozen `TRINETRA.exe`:** `GET /api/v3/application-recovery/reconciliation` → **`HTTP 200`** (`2931.5 ms`, `total_scenarios: 40, mutually_exclusive_sum: 40`).
- **Offline `/incidents`:** **`HTTP 503`** (`3.4 ms`).
