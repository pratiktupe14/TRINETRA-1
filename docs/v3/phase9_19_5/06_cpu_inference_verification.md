# Phase 9.19.5 — 06 CPU Inference Verification

Executed on **all 63 neural `.pt` checkpoints** individually with `torch.load(..., map_location="cpu", weights_only=True)`, real architecture instantiation, two forward passes per model for determinism (`atol=1e-6`), finiteness verification, latency measurement, and `gc.collect()` resource release (`RSS start=360.2 MB`, `peak=376.5 MB`).

## Exact Measured Counts
| Status | Count | Details |
|---|---:|---|
| Neural `.pt` safely loaded (`weights_only=True`) | **63 / 63** | `0` failures |
| Neural `.pt` real CPU forward-pass verified | **58 / 63** | `18` `WM_N1..N6` + `3` TCN ablations + `18` `AC_N1..N6` + `18` `M5..M10` + `1` `StateResidualDynamicsModel` |
| Historical candidates (load-only, frozen) | **5 / 63** | `phase2_3`, `D1`–`D4` |
| Safe JSON classical forward-pass verified | **2 / 5** | `b6_ridge_residual_k1_cic17` + `p97_M4_PCA_Reconstruction` |
| Legacy `.joblib` unsupported for distribution | **3 / 5** | `IsolationForest`, `LOF`, `OneClassSVM` |

## Representative Verified Latencies (CPU, Single Sample, Median of 5 Runs)
| Model | Architecture | Input Dim | Output Shape | Params | Median (ms) |
|---|---|---:|---|---:|---:|
| `world_model_best_model` | `StateResidualDynamicsModel` | 280 | `[1, 280]` | 143,816 | 16.715 |
| `wm_n1_residual_mlp_s101_huber_70bc6c` | `WM_N1_RESIDUAL_MLP` | 280 | `[1, 4, 280]` | 70,720 | 1.958 |
| `wm_n2_gru_s101_huber_11e827` | `WM_N2_GRU` | 280 | `[1, 4, 280]` | 102,400 | 6.614 |
| `wm_n3_gru_attention_s101_huber_b4775d` | `WM_N3_GRU_ATTENTION` | 280 | `[1, 4, 280]` | 156,209 | 0.614 |
| `wm_n4_lstm_s101_huber_ff73de` | `WM_N4_LSTM` | 280 | `[1, 4, 280]` | 118,240 | 0.390 |
| `wm_n5_causal_tcn_s101_huber_a8413f` | `WM_N5_CAUSAL_TCN` | 280 | `[1, 4, 280]` | 102,208 | 0.763 |
| `wm_n6_compact_transformer_s101_huber_25e6d3` | `WM_N6_COMPACT_TRANSFORMER` | 280 | `[1, 4, 280]` | 90,400 | 0.979 |
| `exp_m5_dense_ae_s101_55588f11` | `M5_DENSE_AE` | 280 | `[1, 280]` | 14,160 | 0.200 |
| `exp_m6_lstm_ae_s101_e1c8530f` | `M6_LSTM_AE` | 280 | `[1, 8, 280]` | 372,096 | 1.164 |
| `exp_m7_gru_ae_s101_b596b358` | `M7_GRU_AE` | 280 | `[1, 8, 280]` | 279,072 | 1.457 |
| `exp_m8_causal_tcn_s101_0570e93d` | `M8_CAUSAL_TCN` | 280 | `[1, 8, 280]` | 27,184 | 0.308 |
| `exp_m9_transformer_s101_d5de9213` | `M9_TRANSFORMER` | 280 | `[1, 8, 280]` | 11,480 | 0.839 |
| `exp_m10_vae_s101_cd7c765a` | `M10_VAE` | 280 | `[[1,280],[1,8],[1,8]]` | 14,360 | 0.195 |

Zero domain zero-padding used; `AC_N1..N6` verified with exact `in_dim` stored in checkpoint wrapper dict (`['arch', 'seed', 'state_dict', 'in_dim', 'state_dim']`).
