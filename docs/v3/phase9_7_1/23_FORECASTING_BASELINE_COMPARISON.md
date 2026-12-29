# 23 — Causal Next-Step Forecasting vs Persistence Baseline

Evaluated on `CIC17_Wednesday-workingHours` (`n=2993` windows, `horizon=1`, strictly separated from anomaly detection).

| Model | MAE | Persistence MAE | MASE | vs Persistence (MAE %) | RMSE | Persistence RMSE |
|---|---:|---:|---:|---:|---:|---:|
| `M8_CAUSAL_TCN` | 0.723147 | 0.681934 | 1.0604 | -6.04% | 1.411188 | 1.752097 |
| `M9_TRANSFORMER` | 0.72439 | 0.681934 | 1.0623 | -6.23% | 1.416485 | 1.752097 |

**Honest Interpretation:** Neither compact 15-epoch CPU model beat persistence on L1/MAE, while both reduced L2/RMSE by **~19.2–19.5%** (expected under MSE training loss on bursty attack transitions).
