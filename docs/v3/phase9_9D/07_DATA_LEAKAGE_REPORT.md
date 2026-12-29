# 07 — Data Leakage & Causality Report
- Train-only `RobustScaler` (`977dee8c03305f0f`).
- Future-input perturbation causality checks:
  - `WM_N1_RESIDUAL_MLP`: `prefix_max_abs_diff=0.0`, `causal_verified=True`
  - `WM_N2_GRU`: `prefix_max_abs_diff=0.0`, `causal_verified=True`
  - `WM_N3_GRU_ATTENTION`: `prefix_max_abs_diff=0.0`, `causal_verified=True`
  - `WM_N4_LSTM`: `prefix_max_abs_diff=0.0`, `causal_verified=True`
  - `WM_N5_CAUSAL_TCN`: `prefix_max_abs_diff=0.0`, `causal_verified=True`
  - `WM_N6_COMPACT_TRANSFORMER`: `prefix_max_abs_diff=0.0`, `causal_verified=True`
