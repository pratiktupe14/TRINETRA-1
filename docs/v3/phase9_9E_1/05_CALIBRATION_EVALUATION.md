# Calibration Improvement Evaluation (No Final-Eval Peeking)

Independent calibration support: `{"tue_n": 2983, "tue_pos": 1769, "we_firsthalf_n": 1491, "we_firsthalf_pos": 11, "multi_cal_n": 4474, "multi_cal_pos": 1780, "no_final_eval_peeking": true}`

| Dataset | Shift (PSI) | Calibrator | Brier | ECE | Adaptive ECE | Slope | Intercept | ROC-AUC | PR-AUC |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Wed_2ndHalf_HELDOUT | STABLE (0.0682) | Tue-Only Logistic (9.9E) | 0.3451 | 0.4789 | 0.4688 | -2.3832 | -1.1462 | 0.3324 | 0.0903 |
| Wed_2ndHalf_HELDOUT | STABLE (0.0682) | Multi-Day Platt | 0.2029 | 0.2896 | 0.2867 | -2.2623 | -2.9596 | 0.3324 | 0.0903 |
| Wed_2ndHalf_HELDOUT | STABLE (0.0682) | Multi-Day Isotonic | 0.1827 | 0.2692 | 0.2692 | 4.6904 | 0.0111 | 0.5333 | 0.1348 |
| Wed_2ndHalf_HELDOUT | STABLE (0.0682) | Multi-Day Temp-Scaled | 0.2025 | 0.2894 | 0.2861 | -2.3115 | -2.9788 | 0.3324 | 0.0903 |
| Thu_WebAttacks_UNTOUCHED | SIGNIFICANT_SHIFT (0.4355) | Tue-Only Logistic (9.9E) | 0.2876 | 0.2777 | 0.2777 | 1.2681 | -1.2659 | 0.5675 | 0.3368 |
| Thu_WebAttacks_UNTOUCHED | SIGNIFICANT_SHIFT (0.4355) | Multi-Day Platt | 0.2181 | 0.0865 | 0.0865 | 1.2034 | -0.3006 | 0.5675 | 0.3368 |
| Thu_WebAttacks_UNTOUCHED | SIGNIFICANT_SHIFT (0.4355) | Multi-Day Isotonic | 0.2215 | 0.0914 | 0.0914 | 2.2417 | 0.1026 | 0.5121 | 0.3152 |
| Thu_WebAttacks_UNTOUCHED | SIGNIFICANT_SHIFT (0.4355) | Multi-Day Temp-Scaled | 0.2181 | 0.0867 | 0.0867 | 1.2292 | -0.2907 | 0.5675 | 0.3368 |
| Fri_DDos_UNTOUCHED | SIGNIFICANT_SHIFT (0.798) | Tue-Only Logistic (9.9E) | 0.3369 | 0.4564 | 0.4552 | -7.048 | -0.1927 | 0.0575 | 0.1954 |
| Fri_DDos_UNTOUCHED | SIGNIFICANT_SHIFT (0.798) | Multi-Day Platt | 0.2912 | 0.3604 | 0.411 | -6.6929 | -5.5589 | 0.0575 | 0.1954 |
| Fri_DDos_UNTOUCHED | SIGNIFICANT_SHIFT (0.798) | Multi-Day Isotonic | 0.2266 | 0.0638 | 0.0638 | 26.0174 | 9.831 | 0.4457 | 0.3186 |
| Fri_DDos_UNTOUCHED | SIGNIFICANT_SHIFT (0.798) | Multi-Day Temp-Scaled | 0.2898 | 0.3561 | 0.41 | -6.8406 | -5.6167 | 0.0575 | 0.1954 |

## Uncertainty-Aware Abstention (`Fri-DDos K=10`, val p90 disagreement threshold `0.39117`)
- Coverage: `0.6007` | Abstention: `0.3993`
- All Fri-DDos: Brier `0.2912`, ECE `0.3604`
- Kept-only (90% lower disagreement): Brier `0.1658`, ECE `0.3795`

**Honest conclusion:** Multi-day Isotonic reduced `Fri-DDos` ECE from `0.4564` -> `0.0638` and `Thu-WebAttacks` ECE from `0.2777` -> `0.0914`, **however** `Wed_2ndHalf_HELDOUT` ECE remained `0.2692` (`> 0.10` target) and `Fri-DDos` ranking should be checked carefully against small episode count (`n=2`). Target `ECE <= 0.10` is **not** robustly achieved across all held-out regimes. Never treat uncalibrated heuristic risk scores as calibrated probabilities.
