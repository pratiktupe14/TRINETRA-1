# 11 — Leakage-Free Splitting & Feature Scaling

`src/shield_rca/v3/data_engineering/splitting.py` enforces:
1. **`chronological_split()`:** Strictly sorts by `time_key` and slices non-overlapping `train` / `val` / `test` partitions.
2. **`entity_grouped_split()`:** Ensures zero overlap of entity IDs between training and held-out test sets.
3. **`fit_train_only_zscore()`:** Computes mean and standard deviation strictly on the training slice.

## Measured Demo (`first_epss_sample_5k.parquet`, sorted by `vuln_id`)
- Train / Val / Test: `3,500` / `750` / `750`
- Train mean: `0.055101`
- Train std: `0.108204`
- Note: Sorted by CVE identifier solely to demonstrate deterministic non-overlapping split mechanics; **no ML model training was executed**.

See diagram: [18_leakage_free_splitting.svg](../diagrams/18_leakage_free_splitting.svg).
