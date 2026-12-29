# 03 — Phase 9.7.1 Scientific Reconciliation
- **18/18 Neural Checkpoints Independently Verified:** `all_exist=True`, `all_sha256_match=True`, `all_reload_finite=True`, `all_param_changed=True`.
- **Key reconciled findings:**
  - `M11_Ensemble_Classical` ROC-AUC `0.8195` (rank discrimination, NOT ordinary accuracy), F1 `0.2065` under benign-only `p95` threshold and `2.67%` Wednesday attack prevalence.
  - `M5_DENSE_AE` cross-dataset shift: `0.7952 ± 0.0065` (`CIC17 Wed`) → `0.6148 ± 0.0073` (`CSE18 Wed`).
  - `M8_CAUSAL_TCN` / `M9_TRANSFORMER` forecasting: RMSE improved `~19.2–19.5%` vs persistence while MAE degraded `~6.0–6.2%` (`MASE=1.060–1.062`).
  - `CTU-13 S1` `2,824,636` raw flows: `NORMAL=30,387`, `BACKGROUND=2,753,288` (NOT verified benign), `BOTNET=40,961`, first botnet row `675,613`.
  - No models promoted; no expensive GPU training started during Phase 9.8.
