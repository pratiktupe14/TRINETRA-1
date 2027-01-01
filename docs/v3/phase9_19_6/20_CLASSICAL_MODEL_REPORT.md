# Phase 9.19.6 — 20 Classical Model Report

- `p99bc_b6_ridge_residual_k1_cic17` (`Ridge`): **safely exported** to `trinetra-safe-linear-v1` JSON (`coef`, `intercept`), verified `max_abs_diff < 1e-4`, running in packaged frozen `TRINETRA.exe` (`4.701 ms`).
- `p97_M4_PCA_Reconstruction` (`PCA`): **safely exported** to `trinetra-safe-pca-v1` JSON (`mean`, `components`), verified `max_abs_diff < 1e-6`, running in packaged frozen `TRINETRA.exe` (`0.175 ms`).
- `p97_M1_IsolationForest`, `p97_M2_LOF_Novelty`, `p97_M3_OneClassSVM`: honestly classified **`LEGACY_MODEL_UNSUPPORTED_FOR_DISTRIBUTION`** — untrusted pickle/joblib loading is NEVER enabled.
