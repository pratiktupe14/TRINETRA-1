# First-Run Setup Experience

- Implemented in `src/shield_rca/v3/desktop/first_run.py` (`FirstRunSetupManager`).
- Persists `config/desktop_setup.json` with `research_only: true`, `safe_mode: true`, `offline_only: true`, `privacy_telemetry_opt_in`, optional dataset/model roots (skippable), discovered capabilities, and DB status.
- Initializes empty `databases/trinetra_desktop_state.sqlite` in **SQLite WAL** mode with **zero fake incidents** (`incidents` table absent by design).
- Fixed bug caught during testing: explicit missing `model_root` now reports `MODEL_UNAVAILABLE` instead of falling back to `AVAILABLE_LOCAL_DEV`.
