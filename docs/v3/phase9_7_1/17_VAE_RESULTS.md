# M10 Variational Autoencoder Results (3-Seed Real CPU Training)

Separate MSE reconstruction + `0.05 * KL` ELBO; strong ROC-AUC (`0.7900 ± 0.0088`) and fast CPU training (`2.58s` mean). Latent variance is NOT calibrated security probability.

| Seed | Device | Epochs (Best) | Loss Start→Best Val | dW L2 | CIC17 ROC-AUC | PR-AUC | F1 | CSE18 ROC-AUC | Duration (ms) | SHA-256 (12) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 42 | `cpu` | 15 (14) | 2.594433 → 0.948489 | 11.2476 | 0.7906 | 0.1264 | 0.168 | 0.6075 | 3038.2 | `3d1c56281ffb` |
| 101 | `cpu` | 15 (14) | 2.55495 → 0.99995 | 10.7553 | 0.7809 | 0.1072 | 0.1502 | 0.6087 | 2397.5 | `6ec33884b2a2` |
| 202 | `cpu` | 15 (15) | 2.523664 → 1.002572 | 11.3116 | 0.7984 | 0.1308 | 0.1725 | 0.6062 | 2291.1 | `17c1aa828aaf` |
