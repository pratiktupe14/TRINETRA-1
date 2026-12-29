# Code Inventory & Reproducibility

## New Backend Modules (`src/shield_rca/v3/predictive_world_model/`)
- `early_warning_engine.py`
- `uncertainty_explainability.py`
- `integration_bridges.py`
- `storage_99e.py`

## API & Frontend
- `configs/api/v3_predictive_world_model_routes.py` (extended with 7 `/phase9-9e/*` endpoints)
- `src/pages/predictive_world_model/{PwmEarlyWarningPage,PwmUncertaintyPage,PwmAttributionPage,PwmDigitalTwinPage}.jsx`
- `src/pages/predictive_world_model/PwmOverviewPage.jsx` (updated header subtitle)
- `src/config/navigation.js`, `src/App.jsx`

## Validation & Tests
- `scripts/run_phase9_9e_validation.py`
- `scripts/verify_phase9_9e_browser.py`
- `tests/test_phase9_9e_predictive_intel.py`
