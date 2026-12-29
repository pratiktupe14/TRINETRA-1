# Multi-Seed & Leave-One-Scenario-Family-Out (LOSO) Generalization

## Multi-Seed Stats (`AC_N1–N6`, 3 seeds each)
| Arch | Test Mean | Median | Std | Worst Seed | Unseen Mean | Unseen Worst |
| --- | --- | --- | --- | --- | --- | --- |
| AC_N1_RESIDUAL_MLP | 0.0157 | 0.01516 | 0.00094 | 0.01702 | 0.03058 | 0.03113 |
| AC_N2_GRU | 0.01584 | 0.01583 | 0.00078 | 0.0168 | 0.02954 | 0.02987 |
| AC_N3_GRU_ATTENTION | 0.01524 | 0.01518 | 0.00069 | 0.01612 | 0.02744 | 0.02834 |
| AC_N4_LSTM | 0.01419 | 0.01411 | 0.0002 | 0.01447 | 0.02771 | 0.02937 |
| AC_N5_CAUSAL_TCN | 0.01479 | 0.01482 | 0.00062 | 0.01554 | 0.02971 | 0.03044 |
| AC_N6_COMPACT_TRANSFORMER | 0.01854 | 0.01897 | 0.00114 | 0.01967 | 0.03313 | 0.0352 |

## Leave-One-Scenario-Family-Out CV
| Held Out | n_test | Persist MAE | Ridge SA MAE | RF SA MAE | RF Imp % | AC_B6 Empirical |
| --- | --- | --- | --- | --- | --- | --- |
| F01 | 500 | 0.03211 | 0.05324 | 0.03062 | 4.64 | UNKNOWN_SCENARIO_UNSUPPORTED |
| F04 | 500 | 0.02878 | 0.02858 | 0.01586 | 44.87 | UNKNOWN_SCENARIO_UNSUPPORTED |
| F05 | 500 | 0.0262 | 0.02641 | 0.01167 | 55.46 | UNKNOWN_SCENARIO_UNSUPPORTED |
| F08 | 500 | 0.02851 | 0.02978 | 0.01627 | 42.93 | UNKNOWN_SCENARIO_UNSUPPORTED |
| F11 | 500 | 0.02709 | 0.03752 | 0.01334 | 50.78 | UNKNOWN_SCENARIO_UNSUPPORTED |
| F16 | 500 | 0.02422 | 0.02756 | 0.0223 | 7.91 | UNKNOWN_SCENARIO_UNSUPPORTED |
| F19 | 500 | 0.03602 | 0.03928 | 0.02426 | 32.66 | UNKNOWN_SCENARIO_UNSUPPORTED |
