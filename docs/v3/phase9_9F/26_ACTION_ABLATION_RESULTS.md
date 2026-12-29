# Action Ablation & Shuffled-Action Negative Control

- `AC_B2_StateOnly_Ridge`: MAE `0.03335` (`-50.46%` vs persistence)
- `AC_B3_StateAction_Ridge`: MAE `0.02583` (`-16.54%` vs persistence)
- `AC_B3_ShuffledAction_Control`: MAE `0.0367` (`-65.56%` vs persistence)

Substantial degradation under shuffled actions confirms genuine action-effect learning rather than blind state memorization.
