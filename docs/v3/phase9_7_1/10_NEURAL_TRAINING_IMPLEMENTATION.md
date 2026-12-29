# 10 — Neural Training Engine Implementation

Implemented in `src/shield_rca/v3/anomaly_intelligence/training_engine.py`:
- Real PyTorch `AdamW` + `CosineAnnealingLR` + gradient clipping (`1.0`) + finite loss checks.
- Strict `model.train()` vs `model.eval()` (`torch.no_grad()`) separation.
- Chronological sliding windows (`seq_len=8`, `num_workers=0`) for `M6`–`M9`; tabular `280-D` vectors for `M5`, `M10`.
- Strict causal next-step forecasting objective (`x[:, :-1, :] → x[:, 1:, :]`) for `M8_CAUSAL_TCN` and `M9_TRANSFORMER`; separate reconstruction MSE + `beta * KL` ELBO for `M10_VAE`.
- Validation early stopping (`patience=4`), atomic `.tmp` + `fsync` + `os.replace` checkpoint saving with SHA-256 (`weights_only=True` safe).
- Initial/final parameter SHA-256 fingerprints + L2 weight delta verification.
- Fresh isolated subprocess reload check (`max_abs_diff < 1e-5`).
- Cooperative cancellation (`threading.Event` or flag file) + interrupted-training resume checkpointing.
- Strict hardware gating refusing `cuda` when `C: < 15 GB` or `RAM < 4 GB`.
