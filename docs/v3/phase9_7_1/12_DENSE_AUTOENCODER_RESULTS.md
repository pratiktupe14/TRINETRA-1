# M5 Dense Autoencoder Results (3-Seed Real CPU Training)

Tabular `280-D` reconstruction; strongest neural ROC-AUC (`0.7952 ± 0.0065`) and cross-dataset `CSE18` (`0.6148 ± 0.0073`).

| Seed | Device | Epochs (Best) | Loss Start→Best Val | dW L2 | CIC17 ROC-AUC | PR-AUC | F1 | CSE18 ROC-AUC | Duration (ms) | SHA-256 (12) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 42 | `cpu` | 15 (15) | 2.428815 → 0.765257 | 9.4141 | 0.7992 | 0.1346 | 0.1736 | 0.6174 | 9250.9 | `04056f83fcd4` |
| 101 | `cpu` | 15 (15) | 2.343785 → 0.7652 | 9.8504 | 0.7987 | 0.1441 | 0.1646 | 0.6204 | 5114.8 | `8151dae9fd91` |
| 202 | `cpu` | 15 (15) | 2.458417 → 0.759285 | 10.5972 | 0.7877 | 0.1183 | 0.1527 | 0.6065 | 4007.9 | `ef9827bd4538` |
