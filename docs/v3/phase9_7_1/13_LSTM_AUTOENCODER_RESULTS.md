# M6 LSTM Autoencoder Results (3-Seed Real CPU Training)

Chronological `seq_len=8` sequence reconstruction; slower than GRU (`35.8s` vs `10.6s` mean) with similar ROC-AUC (`0.6344 ± 0.0008`).

| Seed | Device | Epochs (Best) | Loss Start→Best Val | dW L2 | CIC17 ROC-AUC | PR-AUC | F1 | CSE18 ROC-AUC | Duration (ms) | SHA-256 (12) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 42 | `cpu` | 15 (15) | 2.624412 → 2.289595 | 45.5089 | 0.6345 | 0.0453 | 0.084 | 0.5108 | 39438.3 | `5df2d24e5a28` |
| 101 | `cpu` | 15 (15) | 2.626769 → 2.282389 | 46.1189 | 0.6336 | 0.0452 | 0.083 | 0.5196 | 44316.5 | `b43f8b8e3e3b` |
| 202 | `cpu` | 15 (15) | 2.635787 → 2.28531 | 45.3872 | 0.6352 | 0.0452 | 0.084 | 0.5215 | 23605.1 | `5537bf8fdef7` |
