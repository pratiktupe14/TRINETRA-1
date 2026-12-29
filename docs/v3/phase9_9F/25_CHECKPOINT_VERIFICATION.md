# Fresh-Process Checkpoint Verification

```json
[
  {
    "arch": "AC_N1_RESIDUAL_MLP",
    "checkpoint": "ac_n1_residual_mlp_s42.pt",
    "subprocess_result": "OK True [4, 15]",
    "ok": true
  },
  {
    "arch": "AC_N2_GRU",
    "checkpoint": "ac_n2_gru_s42.pt",
    "subprocess_result": "OK True [4, 15]",
    "ok": true
  },
  {
    "arch": "AC_N3_GRU_ATTENTION",
    "checkpoint": "ac_n3_gru_attention_s42.pt",
    "subprocess_result": "OK True [4, 15]",
    "ok": true
  },
  {
    "arch": "AC_N4_LSTM",
    "checkpoint": "ac_n4_lstm_s42.pt",
    "subprocess_result": "OK True [4, 15]",
    "ok": true
  },
  {
    "arch": "AC_N5_CAUSAL_TCN",
    "checkpoint": "ac_n5_causal_tcn_s42.pt",
    "subprocess_result": "OK True [4, 15]",
    "ok": true
  },
  {
    "arch": "AC_N6_COMPACT_TRANSFORMER",
    "checkpoint": "ac_n6_compact_transformer_s42.pt",
    "subprocess_result": "OK True [4, 15]",
    "ok": true
  }
]
```

All `18` checkpoints verified SHA-256 + immediate reload; `6/6` seed-42 architectures verified in fresh Python subprocesses.
