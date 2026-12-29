# Phase 9.9D Checkpoint Reconciliation Matrix (18 Neural + 3 TCN Ablations)

## 18 Multi-Seed Checkpoints (6 Architectures x 3 Seeds)
| ID | Arch | Seed | Exists | SHA-256 | Finite | Det Reload | max_abs_diff | Prior Subproc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wm_n1_residual_mlp_s42_huber_fcd2ac | WM_N1_RESIDUAL_MLP | 42 | True | True | True | True | 0.0 | True |
| wm_n1_residual_mlp_s101_huber_70bc6c | WM_N1_RESIDUAL_MLP | 101 | True | True | True | True | 0.0 | False |
| wm_n1_residual_mlp_s202_huber_92d64f | WM_N1_RESIDUAL_MLP | 202 | True | True | True | True | 0.0 | False |
| wm_n2_gru_s42_huber_1815c1 | WM_N2_GRU | 42 | True | True | True | True | 0.0 | True |
| wm_n2_gru_s101_huber_11e827 | WM_N2_GRU | 101 | True | True | True | True | 0.0 | False |
| wm_n2_gru_s202_huber_bd7fb9 | WM_N2_GRU | 202 | True | True | True | True | 0.0 | False |
| wm_n3_gru_attention_s42_huber_8124e5 | WM_N3_GRU_ATTENTION | 42 | True | True | True | True | 0.0 | True |
| wm_n3_gru_attention_s101_huber_b4775d | WM_N3_GRU_ATTENTION | 101 | True | True | True | True | 0.0 | False |
| wm_n3_gru_attention_s202_huber_af0b72 | WM_N3_GRU_ATTENTION | 202 | True | True | True | True | 0.0 | False |
| wm_n4_lstm_s42_huber_3b18b8 | WM_N4_LSTM | 42 | True | True | True | True | 0.0 | True |
| wm_n4_lstm_s101_huber_ff73de | WM_N4_LSTM | 101 | True | True | True | True | 0.0 | False |
| wm_n4_lstm_s202_huber_eb4484 | WM_N4_LSTM | 202 | True | True | True | True | 0.0 | False |
| wm_n5_causal_tcn_s42_huber_7c954b | WM_N5_CAUSAL_TCN | 42 | True | True | True | True | 0.0 | True |
| wm_n5_causal_tcn_s101_huber_a8413f | WM_N5_CAUSAL_TCN | 101 | True | True | True | True | 0.0 | False |
| wm_n5_causal_tcn_s202_huber_3382af | WM_N5_CAUSAL_TCN | 202 | True | True | True | True | 0.0 | False |
| wm_n6_compact_transformer_s42_huber_b44471 | WM_N6_COMPACT_TRANSFORMER | 42 | True | True | True | True | 0.0 | True |
| wm_n6_compact_transformer_s101_huber_25e6d3 | WM_N6_COMPACT_TRANSFORMER | 101 | True | True | True | True | 0.0 | False |
| wm_n6_compact_transformer_s202_huber_9c429b | WM_N6_COMPACT_TRANSFORMER | 202 | True | True | True | True | 0.0 | False |

## 3 TCN Loss Ablation Checkpoints
| File | Loss | SHA-256 Prefix | Finite Weights | Finite Pred |
| --- | --- | --- | --- | --- |
| wm_n5_causal_tcn_s42_huber_7573eb.pt | huber | 3abf6f28492bf28d | True | True |
| wm_n5_causal_tcn_s42_mae_f3381b.pt | mae | 874dd4c56848e074 | True | True |
| wm_n5_causal_tcn_s42_mse_260cb0.pt | mse | 963d2e75b598af62 | True | True |

Note: All 18 checkpoints exist, match SHA-256, contain strictly finite weights, and pass deterministic reload with `max_abs_diff = 0.0`. Fresh-process subprocess reload was verified on 6 seed-42 representatives in Phase 9.9D.
