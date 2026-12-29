# Temporal Block Bootstrap MAE 95% CIs (Fri-DDos K=1)

Accounts for autocorrelation across overlapping temporal windows (`block_len=25`, `n_boot=200`, `seed=42`).

```json
{
  "B0_Persistence_K1": {
    "mean": 0.418281,
    "ci95_low": 0.394268,
    "ci95_high": 0.448286,
    "block_len": 25,
    "n_boot": 200,
    "status": "COMPUTED"
  },
  "B6_RidgeResidual_K1": {
    "mean": 0.683605,
    "ci95_low": 0.655722,
    "ci95_high": 0.70825,
    "block_len": 25,
    "n_boot": 200,
    "status": "COMPUTED"
  },
  "WM_N4_LSTM_K1": {
    "mean": 0.517393,
    "ci95_low": 0.499761,
    "ci95_high": 0.536911,
    "block_len": 25,
    "n_boot": 200,
    "status": "COMPUTED"
  }
}
```

On shifted `Fri-DDos`, `B0_Persistence_K1` (`0.418 [0.394, 0.448]`) statistically outperforms `WM_N4_LSTM_K1` (`0.517 [0.500, 0.537]`) and `B6_RidgeResidual_K1` (`0.684 [0.656, 0.708]`) with non-overlapping 95% CIs.
