# Ensemble Multi-Horizon Evaluation Results

| Ensemble | Dataset | H | MAE | Persist MAE | Imp vs Persist % | MASE |
| --- | --- | --- | --- | --- | --- | --- |
| Ensemble_EqualWeight | Wednesday_PREV_EVAL | 1 | 0.651546 | 0.705293 | 7.62 | 0.913 |
| Ensemble_EqualWeight | Wednesday_PREV_EVAL | 10 | 0.84643 | 1.027034 | 17.59 | 1.186 |
| Ensemble_EqualWeight | Thursday_WebAttacks_UNTOUCHED | 1 | 0.592346 | 0.600526 | 1.36 | 0.83 |
| Ensemble_EqualWeight | Thursday_WebAttacks_UNTOUCHED | 10 | 0.80614 | 0.874026 | 7.77 | 1.1296 |
| Ensemble_EqualWeight | Friday_DDos_UNTOUCHED | 1 | 0.517877 | 0.418281 | -23.81 | 0.7257 |
| Ensemble_EqualWeight | Friday_DDos_UNTOUCHED | 10 | 0.803157 | 0.754103 | -6.5 | 1.1254 |
| Ensemble_EqualWeight | CSE18_EXTERNAL | 1 | 0.724384 | 0.637022 | -13.71 | 1.015 |
| Ensemble_EqualWeight | CSE18_EXTERNAL | 10 | 0.811848 | 0.67202 | -20.81 | 1.1376 |
| Ensemble_ValWeighted | Wednesday_PREV_EVAL | 1 | 0.651466 | 0.705293 | 7.63 | 0.9128 |
| Ensemble_ValWeighted | Wednesday_PREV_EVAL | 10 | 0.846018 | 1.027034 | 17.63 | 1.1854 |
| Ensemble_ValWeighted | Thursday_WebAttacks_UNTOUCHED | 1 | 0.592591 | 0.600526 | 1.32 | 0.8303 |
| Ensemble_ValWeighted | Thursday_WebAttacks_UNTOUCHED | 10 | 0.806284 | 0.874026 | 7.75 | 1.1298 |
| Ensemble_ValWeighted | Friday_DDos_UNTOUCHED | 1 | 0.518887 | 0.418281 | -24.05 | 0.7271 |
| Ensemble_ValWeighted | Friday_DDos_UNTOUCHED | 10 | 0.803975 | 0.754103 | -6.61 | 1.1265 |
| Ensemble_ValWeighted | CSE18_EXTERNAL | 1 | 0.724311 | 0.637022 | -13.7 | 1.0149 |
| Ensemble_ValWeighted | CSE18_EXTERNAL | 10 | 0.812284 | 0.67202 | -20.87 | 1.1382 |
| Ensemble_Ridge_LSTM | Wednesday_PREV_EVAL | 1 | 0.659239 | 0.705293 | 6.53 | 0.9237 |
| Ensemble_Ridge_LSTM | Wednesday_PREV_EVAL | 10 | 0.847793 | 1.027034 | 17.45 | 1.1879 |
| Ensemble_Ridge_LSTM | Thursday_WebAttacks_UNTOUCHED | 1 | 0.610933 | 0.600526 | -1.73 | 0.856 |
| Ensemble_Ridge_LSTM | Thursday_WebAttacks_UNTOUCHED | 10 | 0.820229 | 0.874026 | 6.16 | 1.1493 |
| Ensemble_Ridge_LSTM | Friday_DDos_UNTOUCHED | 1 | 0.563243 | 0.418281 | -34.66 | 0.7892 |
| Ensemble_Ridge_LSTM | Friday_DDos_UNTOUCHED | 10 | 0.843098 | 0.754103 | -11.8 | 1.1814 |
| Ensemble_Ridge_LSTM | CSE18_EXTERNAL | 1 | 0.736557 | 0.637022 | -15.63 | 1.0321 |
| Ensemble_Ridge_LSTM | CSE18_EXTERNAL | 10 | 0.842635 | 0.67202 | -25.39 | 1.1807 |
| Ensemble_Ridge_Transformer | Wednesday_PREV_EVAL | 1 | 0.670718 | 0.705293 | 4.9 | 0.9398 |
| Ensemble_Ridge_Transformer | Wednesday_PREV_EVAL | 10 | 0.849502 | 1.027034 | 17.29 | 1.1903 |
| Ensemble_Ridge_Transformer | Thursday_WebAttacks_UNTOUCHED | 1 | 0.626231 | 0.600526 | -4.28 | 0.8775 |
| Ensemble_Ridge_Transformer | Thursday_WebAttacks_UNTOUCHED | 10 | 0.834906 | 0.874026 | 4.48 | 1.1699 |
| Ensemble_Ridge_Transformer | Friday_DDos_UNTOUCHED | 1 | 0.594624 | 0.418281 | -42.16 | 0.8332 |
| Ensemble_Ridge_Transformer | Friday_DDos_UNTOUCHED | 10 | 0.880974 | 0.754103 | -16.82 | 1.2344 |
| Ensemble_Ridge_Transformer | CSE18_EXTERNAL | 1 | 0.763029 | 0.637022 | -19.78 | 1.0692 |
| Ensemble_Ridge_Transformer | CSE18_EXTERNAL | 10 | 0.898507 | 0.67202 | -33.7 | 1.259 |

**Observation:** On `Wednesday_PREV_EVAL` (`K=10`), `Ensemble_ValWeighted` achieved MAE `0.846018` (`+17.63%` vs persistence). On untouched `Thursday_WebAttacks` (`K=10`), it achieved `+7.75%`. On severely shifted `Friday_DDos` (`PSI=0.798`) and external `CSE18` (`PSI=2.545`), all ensembles underperformed persistence (`-6.50%` to `-42.16%`), illustrating distribution-shift sensitivity in raw state forecasting.
