# Honest Limitations & Negative Scientific Results

1. **Stealthy WebAttacks generalization failure:** ROC-AUC `0.4145–0.4325` on untouched `CIC17_Thu_WebAttacks` (`84–92/102` episodes missed). Volumetric 280-D state dynamics do not reliably expose low-volume HTTP payloads.
2. **Severe distribution shift:** `Mon->Fri_DDos` (`PSI=0.798`) and `Mon->CSE18` (`PSI=2.545`) caused all learned models & ensembles to trail persistence in raw MAE (`-6.5%` to `-42.2%`).
3. **Uncalibrated warning probabilities:** Heuristic risk mapping produced `ECE=0.4564` and `Brier=0.3369` on Fri-DDos K=10.
4. **High unmatched false warning counts:** `36–100` unmatched warnings across evaluated sessions.
5. **Small episode sample size on Fri-DDos:** Only `2` contiguous attack episodes limit statistical confidence of episode-level recall (`1/2`).
6. **Hardware/GPU constraint:** RTX 3050 remained `BLOCKED_RESOURCE` (`C: < 15 GB`, `RAM < 4 GB`); all Phase 9.9E evaluations ran strictly on CPU.
7. **No wall-clock lead seconds:** Window steps are strictly reported as `window_step`.
