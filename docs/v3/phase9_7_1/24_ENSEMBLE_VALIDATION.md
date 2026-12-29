# 24 — Ensemble Validation (`M11`)

- **`M11_Ensemble_Classical`** (`M1+M2+M3+M4`, `val`-normalized): `CIC17_280D` **ROC-AUC `0.8195`**, `PR-AUC 0.2191`, `F1 0.2065` (**best overall ROC-AUC** vs best single `M2_LOF=0.8038` / `M4_PCA=0.8028`).
- **`M11_Ensemble_Hybrid`** (`M1+M4+M5_DENSE_AE+M10_VAE`, `val_benign` z-normalized): `ROC-AUC 0.7955`, **`PR-AUC 0.1856`**, **`F1 0.1799`**.
- On `CTU13_65D`, `M11_Ensemble_Classical` scored `0.8239` ROC-AUC — honestly **below** `M2_LOF_Novelty` (`0.8702`), demonstrating ensembles do not always win.
