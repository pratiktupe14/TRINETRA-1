# Phase 9.19.5 — 08 Inference Candidate Selection

Selected **10 diverse, safe-loaded, CPU-verified research models** for `TRINETRA-AI-Pack-3.0.0-research-preview.zip` (`2.71 MB` compressed, `LOCAL_RESEARCH_PACK_ONLY`, **`RESEARCH_ONLY`** — NOT production promotion):

| Model ID | Architecture | Domain Contract | Format | Rationale / Known Limitations |
|---|---|---|---|---|
| `p99bc_b6_ridge_residual_k1_cic17` | `RIDGE_SAFE_JSON` | `network_state_280d` | Safe JSON | Historical CIC-IDS2017 Wed: K1 `+4.11%`, K3 `+12.85%`, K5 `+15.23%`, K10 `+16.80%`; shifted/external degraded. |
| `p97_M4_PCA_Reconstruction` | `PCA_SAFE_JSON` | `ctu13_state_65d` | Safe JSON | CTU-13 linear reconstruction baseline; raw MSE is NOT calibrated probability. |
| `wm_n1_residual_mlp_s42_huber_fcd2ac` | `WM_N1_RESIDUAL_MLP` | `network_state_280d` | `.pt` (`weights_only=True`) | Direct multi-horizon `H=(1,3,5,10)` baseline MLP. |
| `wm_n2_gru_s42_huber_1815c1` | `WM_N2_GRU` | `network_state_280d` | `.pt` (`weights_only=True`) | Recurrent sequence dynamics forecaster. |
| `wm_n3_gru_attention_s42_huber_8124e5` | `WM_N3_GRU_ATTENTION` | `network_state_280d` | `.pt` (`weights_only=True`) | Historical causal-attention GRU forecaster. |
| `wm_n4_lstm_s42_huber_3b18b8` | `WM_N4_LSTM` | `network_state_280d` | `.pt` (`weights_only=True`) | Gated-memory sequence forecaster. |
| `wm_n5_causal_tcn_s42_huber_7573eb` | `WM_N5_CAUSAL_TCN` | `network_state_280d` | `.pt` (`weights_only=True`) | Strict left-padded convolutional forecaster. |
| `wm_n6_compact_transformer_s42_huber_b44471` | `WM_N6_COMPACT_TRANSFORMER` | `network_state_280d` | `.pt` (`weights_only=True`) | Upper-triangular causal-masked transformer. |
| `exp_m5_dense_ae_s42_3f3cb7eb` | `M5_DENSE_AE` | `network_state_280d` | `.pt` (`weights_only=True`) | Compact anomaly reconstruction autoencoder. |
| `exp_m10_vae_s42_8159b70a` | `M10_VAE` | `network_state_280d` | `.pt` (`weights_only=True`) | Compact probabilistic VAE reconstruction model. |

Production protected baseline `world_model_best_model` was intentionally NOT duplicated inside the optional pack.
No claim of `20%` forecasting improvement is made.
