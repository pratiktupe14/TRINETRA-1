# M7 GRU Autoencoder Results (3-Seed Real CPU Training)

Chronological `seq_len=8` sequence reconstruction; **~3.4× faster** than LSTM on CPU (`10.6s` vs `35.8s`), ROC-AUC `0.6325 ± 0.0008`.

| Seed | Device | Epochs (Best) | Loss Start→Best Val | dW L2 | CIC17 ROC-AUC | PR-AUC | F1 | CSE18 ROC-AUC | Duration (ms) | SHA-256 (12) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 42 | `cpu` | 15 (15) | 2.5515 → 2.207324 | 38.5425 | 0.6319 | 0.0456 | 0.0902 | 0.5218 | 11285.6 | `51b0aae9f06f` |
| 101 | `cpu` | 15 (15) | 2.544915 → 2.20779 | 38.9688 | 0.6322 | 0.0454 | 0.0956 | 0.5286 | 10584.2 | `3060fd8720bb` |
| 202 | `cpu` | 15 (15) | 2.546039 → 2.208608 | 38.3806 | 0.6334 | 0.0456 | 0.0876 | 0.5221 | 9848.4 | `a624ce98d1ed` |
