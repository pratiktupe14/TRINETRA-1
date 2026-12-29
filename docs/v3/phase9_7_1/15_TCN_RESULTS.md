# M8 Causal TCN Results (3-Seed Real CPU Training)

Strict left-padded causal next-step forecasting; early-stopped at best epochs `4–7`; RMSE `1.411188` vs persistence `1.752097` (lower RMSE, higher MAE `0.723147` vs `0.681934`).

| Seed | Device | Epochs (Best) | Loss Start→Best Val | dW L2 | CIC17 ROC-AUC | PR-AUC | F1 | CSE18 ROC-AUC | Duration (ms) | SHA-256 (12) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 42 | `cpu` | 11 (7) | 2.570429 → 2.032573 | 12.0351 | 0.7136 | 0.0599 | 0.1377 | 0.5192 | 2126.6 | `8a1fb660198e` |
| 101 | `cpu` | 8 (4) | 2.649911 → 2.010044 | 9.7556 | 0.6982 | 0.0554 | 0.1301 | 0.521 | 1507.6 | `df8b43907494` |
| 202 | `cpu` | 9 (5) | 2.541816 → 2.009775 | 9.8900 | 0.6833 | 0.0551 | 0.1303 | 0.5275 | 1750.6 | `d8d66f5d433f` |
