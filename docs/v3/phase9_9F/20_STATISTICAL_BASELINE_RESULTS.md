# Statistical Baseline Results (AC_B0–AC_B6)

## Synthetic Split
| Model | Eval Set | MAE | RMSE | Persist MAE | Imp % | MASE |
| --- | --- | --- | --- | --- | --- | --- |
| AC_B0_Persistence | TEST_SEEN | 0.02217 | 0.10879 | 0.02217 | 0.0 | 1.0004 |
| AC_B1_NoActionEmpirical | TEST_SEEN | 0.02246 | 0.11015 | 0.02217 | -1.33 | 1.0137 |
| AC_B2_StateOnly_Ridge | TEST_SEEN | 0.03335 | 0.1001 | 0.02217 | -50.46 | 1.5052 |
| AC_B3_StateAction_Ridge | TEST_SEEN | 0.02583 | 0.07238 | 0.02217 | -16.54 | 1.1658 |
| AC_B3_ShuffledAction_Control | TEST_SEEN | 0.0367 | 0.11111 | 0.02217 | -65.56 | 1.6563 |
| AC_B4_StateAction_RF | TEST_SEEN | 0.01134 | 0.05421 | 0.02217 | 48.84 | 0.5118 |
| AC_B5_StateAction_HGB | TEST_SEEN | 0.01285 | 0.05287 | 0.02217 | 42.01 | 0.5801 |
| AC_B6_ScenarioEmpirical | TEST_SEEN | 0.01032 | 0.04918 | 0.02217 | 53.44 | 0.4657 |
| AC_B0_Persistence | UNSEEN_SCENARIOS | 0.03012 | 0.1308 | 0.03012 | 0.0 | 1.3593 |
| AC_B3_StateAction_Ridge | UNSEEN_SCENARIOS | 0.03221 | 0.09224 | 0.03012 | -6.96 | 1.4538 |
| AC_B4_StateAction_RF | UNSEEN_SCENARIOS | 0.02466 | 0.09066 | 0.03012 | 18.13 | 1.1128 |
| AC_B5_StateAction_HGB | UNSEEN_SCENARIOS | 0.02241 | 0.08539 | 0.03012 | 25.61 | 1.0111 |

## Controlled Fixture Split
| Model | Eval Set | MAE | RMSE | Persist MAE | Imp % | MASE |
| --- | --- | --- | --- | --- | --- | --- |
| AC_B0_Persistence | TEST_SEEN | 0.00314 | 0.02321 | 0.00314 | 0.0 | 0.0637 |
| AC_B1_NoActionEmpirical | TEST_SEEN | 0.00314 | 0.02321 | 0.00314 | 0.0 | 0.0637 |
| AC_B2_StateOnly_Ridge | TEST_SEEN | 0.03051 | 0.05463 | 0.00314 | -872.99 | 0.6194 |
| AC_B3_StateAction_Ridge | TEST_SEEN | 0.0423 | 0.08028 | 0.00314 | -1248.8 | 0.8586 |
| AC_B3_ShuffledAction_Control | TEST_SEEN | 0.04569 | 0.0872 | 0.00314 | -1356.94 | 0.9275 |
| AC_B4_StateAction_RF | TEST_SEEN | 0.00314 | 0.02321 | 0.00314 | -0.03 | 0.0637 |
| AC_B5_StateAction_HGB | TEST_SEEN | 0.0104 | 0.03379 | 0.00314 | -231.8 | 0.2112 |
| AC_B6_ScenarioEmpirical | TEST_SEEN | 0.00314 | 0.02321 | 0.00314 | 0.0 | 0.0637 |
| AC_B0_Persistence | UNSEEN_SCENARIOS | 0.10268 | 0.2714 | 0.10268 | 0.0 | 2.0844 |
| AC_B3_StateAction_Ridge | UNSEEN_SCENARIOS | 0.06521 | 0.16626 | 0.10268 | 36.49 | 1.3238 |
| AC_B4_StateAction_RF | UNSEEN_SCENARIOS | 0.04022 | 0.15272 | 0.10268 | 60.83 | 0.8164 |
| AC_B5_StateAction_HGB | UNSEEN_SCENARIOS | 0.05265 | 0.17765 | 0.10268 | 48.72 | 1.0688 |
