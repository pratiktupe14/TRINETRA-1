# Phase 9.19.5 — 05 Model Compatibility Matrix

Full 68-row CSV saved to `D:\TRINETRA\releases\v3\phase9_19_5\MODEL_COMPATIBILITY.csv` and `docs/v3/phase9_19_5/MODEL_COMPATIBILITY.csv`.

- **68** registered models (`63` `.pt` neural + `5` `.joblib` classical/statistical).
- **58** neural models passed real deterministic CPU forward passes; **5** historical candidates (`phase2_3`, `D1`–`D4`) load-verified read-only (`weights_only=True`).
- **2** legacy `.joblib` models (`RidgeResidualBaseline`, `PCA_Reconstruction`) cleanly exported to zero-pickle `.safe.json` and equivalence-verified.
- **3** legacy `.joblib` models (`IsolationForest`, `LOF`, `OneClassSVM`) classified `LEGACY_MODEL_UNSUPPORTED_FOR_DISTRIBUTION`.
- Strict domain isolation preserved (`280-D`, `65-D`, `78-D`, `18-D`, `31-D`; zero-padding strictly rejected).
