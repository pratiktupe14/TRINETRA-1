# Phase 9.19.5 — 28 Performance Results

- **Core backend startup (5 restarts):** **`8,402.0 – 11,465.9 ms`** (median **`10,655.0 ms`**, **3.62× faster** vs 9.19.3.1's `38,537.0 ms`).
- **Packaged frozen CPU inference (`10/10` models):** `0.175 ms` (`PCA_SAFE_JSON`) to `80.690 ms` (`M5_DENSE_AE`); `RIDGE_SAFE_JSON` `4.701 ms`, `WM_N3_GRU_ATTENTION` `8.126 ms`, `M10_VAE` `8.368 ms`, `WM_N2_GRU` `15.877 ms`, `WM_N5_CAUSAL_TCN` `17.614 ms`, `WM_N6_COMPACT_TRANSFORMER` `21.709 ms`, `WM_N4_LSTM` `28.482 ms`, `WM_N1_RESIDUAL_MLP` `37.962 ms`.
- **Sequential 63-neural-model forward-pass sweep RSS:** `360.2 MB` start → `376.5 MB` peak (`+16.3 MB`).
- **Clean build footprint:** `5,377` files, `1,339.19 MB` uncompressed, `238.24 MB` NSIS installer (`25.8%` ratio), `460.38 MB` Portable ZIP, **`2.71 MB`** optional AI Pack ZIP.
- **No NVIDIA GPU required** for any verified Core or AI Pack inference workflow.
