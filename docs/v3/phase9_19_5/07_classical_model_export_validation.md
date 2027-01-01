# Phase 9.19.5 — 07 Classical Model Safe Export Validation

All 5 legacy `.joblib` artifacts were SHA-256 verified against the registry before inspection. Original `.joblib` files were preserved 100% untouched.

| Model ID | Python Estimator Type | Safe JSON Export | Classification |
|---|---|---|---|
| `p99bc_b6_ridge_residual_k1_cic17` | `sklearn.linear_model._ridge.Ridge` | **`p99bc_b6_ridge_residual_k1_cic17.safe.json`** (`trinetra-safe-linear-v1`, float64 coef + intercept) | **`SAFE_JSON_EXPORTED_EQUIVALENCE_VERIFIED`** |
| `p97_M4_PCA_Reconstruction` | `sklearn.decomposition._pca.PCA` | **`p97_M4_PCA_Reconstruction.safe.json`** (`trinetra-safe-pca-v1`, float64 mean + components) | **`SAFE_JSON_EXPORTED_EQUIVALENCE_VERIFIED`** |
| `p97_M1_IsolationForest` | `sklearn.ensemble._iforest.IsolationForest` | None (tree ensemble pickle) | **`LEGACY_MODEL_UNSUPPORTED_FOR_DISTRIBUTION`** |
| `p97_M2_LOF_Novelty` | `sklearn.neighbors._lof.LocalOutlierFactor` | None (neighbor graph pickle) | **`LEGACY_MODEL_UNSUPPORTED_FOR_DISTRIBUTION`** |
| `p97_M3_OneClassSVM` | `sklearn.svm._classes.OneClassSVM` | None (kernel SV pickle) | **`LEGACY_MODEL_UNSUPPORTED_FOR_DISTRIBUTION`** |

Model-loading security was **NOT** weakened: `.joblib` and `.pkl` remain strictly banned inside `TRINETRA-AI-Pack`. Only zero-pickle JSON arrays (`coef`, `intercept`, `mean`, `components`) and `weights_only=True` `.pt` tensors are accepted.
