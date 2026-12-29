# Split-Conformal Prediction Intervals (Fri-DDos K=1)

Calibrated strictly on validation residuals (`n_cal=835,240`) and evaluated on untouched `CIC17_Fri_DDos` (`n_eval=835,240`).

| Model | Nominal | Empirical | Gap | Half-Width | Full-Width | n_eval |
| --- | --- | --- | --- | --- | --- | --- |
| B6_RidgeResidual | 80% | 77.54% | -0.0246 | 0.875567 | 1.751134 | 835240 |
| B6_RidgeResidual | 90% | 87.34% | -0.0266 | 1.407469 | 2.814938 | 835240 |
| B6_RidgeResidual | 95% | 94.07% | -0.0093 | 2.282167 | 4.564333 | 835240 |
| WM_N4_LSTM | 80% | 84.99% | 0.0499 | 0.741568 | 1.483135 | 835240 |
| WM_N4_LSTM | 90% | 92.25% | 0.0225 | 1.248687 | 2.497374 | 835240 |
| WM_N4_LSTM | 95% | 96.58% | 0.0158 | 2.323263 | 4.646526 | 835240 |
| WM_N6_TRANSFORMER | 80% | 82.96% | 0.0296 | 0.784561 | 1.569123 | 835240 |
| WM_N6_TRANSFORMER | 90% | 91.51% | 0.0151 | 1.240348 | 2.480697 | 835240 |
| WM_N6_TRANSFORMER | 95% | 96.21% | 0.0121 | 2.12641 | 4.25282 | 835240 |

**Note:** Neural models (`WM_N4_LSTM`, `WM_N6_TRANSFORMER`) slightly over-covered (`+1.21%` to `+4.99%`), while `B6_RidgeResidual` slightly under-covered (`-0.93%` to `-2.66%`) under cross-session distribution shift.
