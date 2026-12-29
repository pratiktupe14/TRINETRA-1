# M9 Compact Transformer Encoder Results (3-Seed Real CPU Training)

Upper-triangular causal attention mask; RMSE `1.416485` vs persistence `1.752097`; MAE `0.72439` vs `0.681934`.

| Seed | Device | Epochs (Best) | Loss Start→Best Val | dW L2 | CIC17 ROC-AUC | PR-AUC | F1 | CSE18 ROC-AUC | Duration (ms) | SHA-256 (12) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 42 | `cpu` | 15 (14) | 2.75396 → 2.019398 | 12.8422 | 0.6847 | 0.0542 | 0.1226 | 0.5479 | 4448.0 | `274458f56c3f` |
| 101 | `cpu` | 15 (14) | 2.774605 → 2.036762 | 13.1826 | 0.675 | 0.0537 | 0.1186 | 0.5561 | 5216.2 | `73e31ca7fe9b` |
| 202 | `cpu` | 14 (10) | 2.73123 → 2.035488 | 12.6588 | 0.671 | 0.0514 | 0.1339 | 0.5236 | 4903.6 | `a837e8bf3826` |
