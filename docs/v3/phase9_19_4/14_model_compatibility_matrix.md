# Phase 9.19.4 — 14 Model Compatibility Matrix

All 5 feature domains remain strictly isolated; zero-padding across incompatible feature domains is forbidden by both `validate_feature_matrix()` and `OfflineAIPackManager.validate_pack()`.

| Feature Contract | Dimension | Domain | Compatible Model Families | Core Bundled | Safe AI Pack Format |
|---|---:|---|---|---|---|
| `network_state_280d` | 280 | CIC-IDS2017 / CSE-CIC-IDS2018 | `StateResidualDynamicsModel`, `CandidateWorldModel` D1–D3, `wm_n1..n6`, `RidgeResidualBaseline` | No | `.pt` (`weights_only=True`) / `.json` |
| `ctu13_state_65d` | 65 | CTU-13 NetFlow | `CandidateWorldModel` D4, `exp_m5..m10`, `M1..M4` classical | No | `.pt` (`weights_only=True`) |
| `flow_features_78d` | 78 | CICFlowMeter flow vector | Feature extraction & telemetry pipelines | Schema only | N/A |
| `packet_features_18d` | 18 | Packet header summary | Packet-level header metrics | Schema only | N/A |
| `legacy_feature_31d` | 31 | Legacy flow domain | Historical compatibility only | No | Rejected unless schema matches |

## Cross-Format Compatibility Policy
- **Allowed in `TRINETRA-AI-Pack`:** `.pt` (`weights_only=True` on CPU) and `.json` coefficient files.
- **Rejected in `TRINETRA-AI-Pack`:** `.pkl`, `.pickle`, `.joblib`, `.exe`, `.dll`, `.pyd`, `.ps1`, `.bat`, `.sh`.
- **Dimension mismatch enforcement:** Verified by `test_ai_pack_security_rejections` (`network_state_280d` with `dim=65` rejected).
