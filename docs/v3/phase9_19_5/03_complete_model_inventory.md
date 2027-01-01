# Phase 9.19.5 — 03 Complete Model Inventory

Full 68-row machine-readable inventory: `D:\TRINETRA\releases\v3\phase9_19_5\MODEL_COMPATIBILITY.csv` (and `docs/v3/phase9_19_5/MODEL_COMPATIBILITY.csv`).

| Metric | Count |
|---|---:|
| Total registered model artifacts (`trinetra_mlg_v3.sqlite`) | **68** |
| Physically available & SHA-256 matched on host | **68** |
| Neural checkpoint artifacts (`.pt`) | **63** |
| Legacy classical / statistical artifacts (`.joblib`) | **5** |
| Models included in Core (`TRINETRA-Core`) | **0** |
| Models included in optional `TRINETRA-AI-Pack` | **10** |
| Missing on development host | **0** |

**Important distinction:** 68 registered artifacts do **NOT** represent 68 independent model architectures — they span multi-seed replicates (`42`, `101`, `202`), loss ablations (`huber`, `mae`, `mse`), historical unpromoted checkpoints, and classical baselines.
