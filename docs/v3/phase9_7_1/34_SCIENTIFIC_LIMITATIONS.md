# 34 — Remaining Scientific Limitations

1. **RTX 3050 GPU Full Training Blocked:** `C:` free (`~8.7 GB < 15.0 GB`) and available RAM (`~3.6–3.9 GB < 4.0 GB`) blocked full GPU training; all 18 multi-seed runs executed honestly on CPU.
2. **Cross-Dataset Domain Shift:** `M5_DENSE_AE` drops from `0.7952` (`CIC17 Wed`) to `0.6148` (`CSE18 Wed`), confirming unresolved domain shift.
3. **Forecasting MAE vs Persistence:** `M8`/`M9` beat persistence on RMSE (`-19%`) but remain `~6%` worse on MAE after 15 CPU epochs.
4. **Class Imbalance & Benign-Only `p95` Thresholds:** Wednesday `F1` (`0.08–0.29`) is limited by `2.67%` attack prevalence and Monday→Wednesday drift.
5. **CTU-13 `BACKGROUND` Ambiguity:** `97.47%` of raw `S1` rows are `BACKGROUND`, not verified benign; scenario-3 training slice includes `26/2500` positives.
