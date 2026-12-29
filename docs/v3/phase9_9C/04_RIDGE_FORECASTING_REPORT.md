# 04 — Multivariate Ridge Forecasting (`B6`)
Artifact: `b6_ridge_residual_k1_cic17.joblib` | SHA-256: `7147c248dc089e25...` | Reload max diff: **`7.62939453125e-06`** (`ok=False`)

| Model | Horizon | MAE | RMSE | MASE | Imp vs Persist (MAE %) | Alpha |
|---|---|---:|---:|---:|---:|---:|
| `B6_RidgeDirect` | K=1 | 0.677412 | 1.418931 | 0.9492 | 3.92% | 500.0 |
| `B6_RidgeResidual` | K=1 | 0.676471 | 1.419203 | 0.9479 | 4.05% | 500.0 |
| `B6_RidgeDirect` | K=3 | 0.824946 | 1.599184 | 1.1559 | 13.12% | 500.0 |
| `B6_RidgeResidual` | K=3 | 0.827771 | 1.601071 | 1.1599 | 12.82% | 500.0 |
| `B6_RidgeDirect` | K=5 | 0.836468 | 1.615886 | 1.1721 | 15.5% | 500.0 |
| `B6_RidgeResidual` | K=5 | 0.839917 | 1.618228 | 1.1769 | 15.15% | 500.0 |
| `B6_RidgeDirect` | K=10 | 0.851875 | 1.633385 | 1.1937 | 17.25% | 500.0 |
| `B6_RidgeResidual` | K=10 | 0.85562 | 1.635902 | 1.1989 | 16.89% | 500.0 |
