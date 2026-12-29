# 08 — Data Leakage Audit

- **CIC-IDS2017 280-D Split:** `CIC17_Monday-WorkingHours[0:4000]` (benign-only train, `0` attacks) → `CIC17_Tuesday-WorkingHours[0:2400]` (val, early stopping + threshold calibration) → `CIC17_Wednesday-workingHours[0:3000]` (unseen attack day test).
- **Index overlap:** `False`
- **Temporal ordering valid:** `True`
- **Exact row overlap (train vs test):** `0`
- **Scaler fit train-only:** `True` (`cic17_monday_benign_robust_scaler.joblib`, SHA-256 `19397567dc4e604d...`)
- **Leakage clean:** **`True`**
- **Threshold calibration:** Frozen `val_benign_p95` computed strictly on validation benign rows — NEVER tuned on final test.
- **CTU-13 65-D Split:** Scenario-isolated (`scenario_3[0:2500]` train with **`26/2500` positive contamination disclosed**, `scenario_1` val, `scenario_2` test).
