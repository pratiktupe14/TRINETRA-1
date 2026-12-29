# Validation-Only Weighted Ensemble Design

Weights are computed strictly from validation-partition inverse MAE (`fit_val_weighted_ensemble` in `src/shield_rca/v3/predictive_world_model/integration_bridges.py`) with zero test/holdout peeking.

```json
{
  "B6_RidgeResidual": 0.2565,
  "WM_N4_LSTM": 0.2498,
  "WM_N6_TRANSFORMER": 0.2502,
  "WM_N3_GRU_ATTN": 0.2435
}
```
