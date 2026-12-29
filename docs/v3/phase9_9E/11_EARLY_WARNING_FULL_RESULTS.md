# Early Warning Full Results (Untouched Holdouts + Wednesday)

| Dataset | Model | ROC-AUC | PR-AUC | Prec | Rec | F1 | Ep Early | Late | Missed | Median Lead (steps) | Unmatched FP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CIC17_Fri_DDos_UNTOUCHED | Historical_CurrentRisk_Baseline | 0.8693 | 0.649 | 0.5361 | 0.0888 | 0.1524 | 1/2 | 1 | 0 | 28.0 | 36 |
| CIC17_Fri_DDos_UNTOUCHED | B6_RidgeResidual_K10 | 0.9425 | 0.8734 | 0.8705 | 0.6307 | 0.7315 | 1/2 | 1 | 0 | 28.0 | 43 |
| CIC17_Fri_DDos_UNTOUCHED | WM_N4_LSTM_K10 | 0.9584 | 0.8881 | 0.9014 | 0.9301 | 0.9155 | 1/2 | 1 | 0 | 28.0 | 48 |
| CIC17_Fri_DDos_UNTOUCHED | WM_N6_TRANSFORMER_K10 | 0.9665 | 0.9343 | 0.8872 | 0.9651 | 0.9245 | 1/2 | 1 | 0 | 28.0 | 55 |
| CIC17_Thu_WebAttacks_UNTOUCHED | Historical_CurrentRisk_Baseline | 0.4144 | 0.2587 | 0.0814 | 0.0076 | 0.0139 | 5/102 | 5 | 92 | 17.0 | 42 |
| CIC17_Thu_WebAttacks_UNTOUCHED | B6_RidgeResidual_K10 | 0.4325 | 0.2614 | 0.1447 | 0.012 | 0.0221 | 15/102 | 3 | 84 | 11.0 | 43 |
| CIC17_Thu_WebAttacks_UNTOUCHED | WM_N4_LSTM_K10 | 0.4145 | 0.2542 | 0.1009 | 0.012 | 0.0214 | 5/102 | 9 | 88 | 11.0 | 58 |
| CIC17_Thu_WebAttacks_UNTOUCHED | WM_N6_TRANSFORMER_K10 | 0.4285 | 0.2605 | 0.1061 | 0.0152 | 0.0266 | 10/102 | 7 | 85 | 9.5 | 67 |
| CIC17_Wed_PREV_EVAL | Historical_CurrentRisk_Baseline | 0.5984 | 0.1011 | 0.1193 | 0.13 | 0.1244 | 11/17 | 1 | 5 | 18.0 | 100 |
| CIC17_Wed_PREV_EVAL | B6_RidgeResidual_K10 | 0.6346 | 0.1635 | 0.1735 | 0.17 | 0.1717 | 8/17 | 2 | 7 | 13.0 | 82 |
| CIC17_Wed_PREV_EVAL | WM_N4_LSTM_K10 | 0.6257 | 0.1359 | 0.2065 | 0.19 | 0.1979 | 11/17 | 1 | 5 | 12.0 | 80 |
| CIC17_Wed_PREV_EVAL | WM_N6_TRANSFORMER_K10 | 0.6555 | 0.1757 | 0.2371 | 0.23 | 0.2335 | 13/17 | 0 | 4 | 14.0 | 87 |

## Scientific Interpretation
1. **Volumetric DDoS (`CIC17_Fri_DDos_UNTOUCHED`):** `WM_N6_TRANSFORMER_K10` achieved ROC-AUC `0.9665`, PR-AUC `0.9343`, F1 `0.9245`, outperforming `Historical_CurrentRisk_Baseline` (`0.8693` / `0.649`) and `B6_RidgeResidual_K10` (`0.9425` / `0.8734`). Note: only 2 contiguous episodes exist (1 early with 28-step lead, 1 onset/late, 0 missed, 55 unmatched false warnings) so episode-level sample size is very small (`n=2`).
2. **Stealthy WebAttacks (`CIC17_Thu_WebAttacks_UNTOUCHED`):** All models performed near-random or below (`ROC 0.4144–0.4325`, `PR 0.2542–0.2614`, `84–92/102` episodes missed). This is an honest negative result showing global L2 state forecasting is insufficient for low-volume application-layer attacks.
3. **Previously evaluated `CIC17_Wed_PREV_EVAL`:** `WM_N6_TRANSFORMER_K10` achieved ROC-AUC `0.6555`, PR-AUC `0.1757`, early recall `13/17` episodes (median lead `14.0` steps, 0 late, 4 missed, 87 unmatched false warnings).
