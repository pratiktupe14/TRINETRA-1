# 25 — Calibration & Uncertainty

- Thresholds calibrated strictly on validation benign rows (`p95`) — zero test-set threshold peeking.
- Low Wednesday F1 (`0.08–0.29`) under benign-only `p95` threshold reflects severe class imbalance (`80/3000 = 2.67%` positives) and domain drift from Monday benign traffic.
- `M10_VAE` KL term tracks regularization separately (`train_kl_history`) and is **NOT** claimed to be calibrated attack probability.
