# Architecture, Dataset Lineage & Feature Contracts

- Package: `src/shield_rca/v3/model_governance/` (`config.py`, `models.py`, `registry_and_lineage.py`, `monitoring_and_eval.py`, `learning_and_bridges.py`, `storage_and_service.py`, `experiments_ml01_ml80.py`).
- Isolated DB: `D:\TRINETRA\dataset\12_processed\model_governance\trinetra_mlg_v3.sqlite` (SQLite WAL).
- Parquet export: `D:\TRINETRA\dataset\12_processed\model_governance\parquet\ml01_ml80_experiments.parquet`.
- Distinct feature contracts enforced without zero-padding: `280-D`, `65-D`, `31-D`, `78-D`, `18-D`.
- Known prior artifact note: `p99bc_b6_ridge_residual_k1_cic17` retains honest `FLOAT32_TOLERANCE_WARN` (`reload_max_abs_diff=7.63e-6`, `prior_reload_ok=False`).
- No second training engine created; existing Phase 9.7, 9.7.1, 9.9, 9.9G (`57` models), 9.10 (`14` roles), and 9.17 Digital Twin reused directly.