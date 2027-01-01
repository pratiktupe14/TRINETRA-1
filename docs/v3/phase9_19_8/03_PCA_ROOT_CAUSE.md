# Phase 9.19.8 — 03 PCA Model Contract Root Cause (`DEF-9197-01`)

## Root Cause (100% Proven from Original Phase 9.7 Artifacts)

- **Artifact exported in Phase 9.19.5:** `D:\TRINETRA\research\v3\phase9_7\candidate_models\M4_PCA_Reconstruction.joblib` (`1,159` B, SHA-256 `75da83d2a3d1226cd0b91bb77f3027a7a01c35e47544dfd7fa5035dddb55dc08`)
- **Actual fitted geometry:** `sklearn.decomposition.PCA(n_components=4)` on **`8` features** (`n_features_in_ = 8`).
- **DB provenance (`trinetra_anomaly_v3.sqlite` `ai_models`):** `feature_contract = 'net_behaviour_v3'`, `dataset = 'ctu13_scenario1_20k'`, `split_hash = '841bb82b6df8f37f'`.
- **Exact 8 features (`features_splits.py:14`):** `["log_dur", "log_pkts", "log_bytes", "bytes_per_pkt", "pkts_per_sec", "bytes_per_sec", "is_tcp", "is_udp"]`.
- **Separate 65-D model confirmed on disk:** `phase9_7_1/candidate_models/CTU13_65D_M4_PCA_Reconstruction.joblib` (`n_features_in_=65, n_components_=32`, `explained_variance_ratio=0.9947`) — NOT the model exported into the AI Pack.
- **Defect:** The AI Pack manifest & schema erroneously labeled the 8-D `net_behaviour_v3` PCA as `ctu13_state_65d` (`input_dim: 65`).

## Resolution

1. Added `"net_behaviour_v3": 8` to `VALID_FEATURE_CONTRACTS` in `offline_ai_pack.py` (keeping `ctu13_state_65d: 65` strictly separate; zero-padding still forbidden).
2. Added hard manifest-vs-artifact `input_dim` and `feature_contract` validation in `OfflineInferenceRuntime.load_model()`.
3. Rebuilt `TRINETRA-AI-Pack-3.0.0-research-preview.zip` with exact `net_behaviour_v3` (`8-D`), embedded `feature_names` & `RobustScaler` parameters, and **zero modification** to trained PCA `mean`/`components`.
4. **Numerical equivalence vs `sklearn.decomposition.PCA`:** max MSE diff = **`6.106e-16`** (machine precision).
5. **New AI Pack ZIP SHA-256:** `c79fa3f0813c7d338fc518961f0a82661316bf289fe51c3aba75c624e3a169c8` (`2,839,164` bytes).
