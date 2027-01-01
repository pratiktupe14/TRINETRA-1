# Phase 9.19.5 — 04 Model Architecture Classification

| Group | Count | Format | Distinct Architectures | Classification |
|---|---:|---|---|---|
| `PROTECTED_OPERATIONAL_OR_HISTORICAL` | 6 | `.pt` | `StateResidualDynamicsModel` (1), `CandidateWorldModel` (5) | `PROTECTED_BASELINE` (1) / `RESEARCH_CHECKPOINT` (5 load-only) |
| `PHASE_9_9D_PREDICTIVE` | 18 | `.pt` | `WM_N1_RESIDUAL_MLP`, `WM_N2_GRU`, `WM_N3_GRU_ATTENTION`, `WM_N4_LSTM`, `WM_N5_CAUSAL_TCN`, `WM_N6_COMPACT_TRANSFORMER` (×3 seeds) | `INFERENCE_CANDIDATE` (6) / `RESEARCH_CHECKPOINT` (12) |
| `PHASE_9_9D_TCN_ABLATION` | 3 | `.pt` | `WM_N5_CAUSAL_TCN` (`huber`/`mae`/`mse`) | `ABLATION_ONLY` |
| `PHASE_9_9F_ACTION_WM` | 18 | `.pt` | `AC_N1..AC_N6` (`ActionConditionedNet` ×3 seeds) | `RESEARCH_CHECKPOINT` (18 forward-pass verified) |
| `PHASE_9_7_1_ANOMALY` | 18 | `.pt` | `M5_DENSE_AE`, `M6_LSTM_AE`, `M7_GRU_AE`, `M8_CAUSAL_TCN`, `M9_TRANSFORMER`, `M10_VAE` (×3 seeds) | `INFERENCE_CANDIDATE` (2) / `RESEARCH_CHECKPOINT` (16) |
| `PHASE_9_9BC_STATISTICAL` | 1 | `.joblib` → `.safe.json` | `RidgeResidualBaseline` (`alpha=500.0`) | `INFERENCE_CANDIDATE` (safe JSON exported) |
| `PHASE_9_7_CLASSICAL` | 4 | `.joblib` | `PCA` (1 → `.safe.json`), `IsolationForest`/`LOF`/`OneClassSVM` (3) | `INFERENCE_CANDIDATE` (1) / `LEGACY_MODEL_UNSUPPORTED_FOR_DISTRIBUTION` (3) |
