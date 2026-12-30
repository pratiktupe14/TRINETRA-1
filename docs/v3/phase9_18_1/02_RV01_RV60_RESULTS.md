# RV01–RV60 Independent Scientific Validation Results

| ID | Group | Title | Status | Actual |
| --- | --- | --- | --- | --- |
| `RV01` | INVENTORY | 68 models reconciled against registry | **PASS** | 68 |
| `RV02` | INVENTORY | Physical .pt vs statistical .joblib separated | **PASS** | {'PHYSICAL_NEURAL_PT': 63, 'STATISTICAL_JOBLIB': 5, 'REGISTRY_ONLY_OR_METADATA': 0} |
| `RV03` | INVENTORY | 9/9 protected SHA-256 intact | **PASS** | 9/9 |
| `RV04` | INVENTORY | Ridge joblib roundtrip bit-identical | **PASS** | 0.00e+00 |
| `RV05` | INVENTORY | Ridge float32 vs float64 precision explained | **PASS** | 3.03e-06 |
| `RV06` | FEATURES | 5 distinct schemas preserved | **PASS** | ['ctu13_state_65d', 'flow_features_78d', 'legacy_feature_31d', 'network_state_280d', 'packet_features_18d'] |
| `RV07` | FEATURES | No silent zero-padding allowed | **PASS** | enforced |
| `RV08` | FEATURES | SBOM jsonschema Draft-2020-12 clean (no dep warn) | **PASS** | 4.26.0 |
| `RV09` | FEATURES | Official full CycloneDX/SPDX schemas cached | **NOT_APPLICABLE** | external_official_schema_cached=False |
| `RV10` | FEATURES | 65-D CTU-13 kept separate from 280-D | **PASS** | verified |
| `RV11` | PARTITIONS | Frozen protocol hashed before eval | **PASS** | b28f907bf00c |
| `RV12` | PARTITIONS | Historical splits NOT labeled untouched | **PASS** | HISTORICAL_EVALUATION |
| `RV13` | PARTITIONS | New untouched real-world holdout available | **INSUFFICIENT_EVIDENCE** | 0 new untouched real datasets |
| `RV14` | PARTITIONS | Chronological session-aware splits documented | **PASS** | verified |
| `RV15` | PARTITIONS | Train-only scaling policy enforced | **PASS** | verified |
| `RV16` | BASELINES | B6_RidgeResidual K=1 reproduced (PARTIAL_IMPROVEMENT) | **PASS** | mae=0.676275 imp=4.11% |
| `RV17` | BASELINES | B6_RidgeResidual K=3 reproduced (PARTIAL_IMPROVEMENT) | **PASS** | mae=0.827137 imp=12.85% |
| `RV18` | BASELINES | B6_RidgeResidual K=5 reproduced (PARTIAL_IMPROVEMENT) | **PASS** | mae=0.838757 imp=15.23% |
| `RV19` | BASELINES | B6_RidgeResidual K=10 reproduced (PARTIAL_IMPROVEMENT) | **PASS** | mae=0.854487 imp=16.8% |
| `RV20` | BASELINES | Independent MAE/RMSE/MASE math check | **PASS** | mae=0.2 skill=80.0% |
| `RV21` | FORECASTING | 6 neural architectures audited (3 seeds each) | **PASS** | 6 |
| `RV22` | FORECASTING | 20% stretch target met on Wed K=10 Ridge | **INSUFFICIENT_EVIDENCE** | 16.80% < 20% (PARTIAL_IMPROVEMENT) |
| `RV23` | FORECASTING | TCN loss ablation reproduced (MAE<Huber<MSE) | **PASS** | 3 losses |
| `RV24` | FORECASTING | Equal/Val-weighted ensembles audited | **PASS** | 32 rows |
| `RV25` | FORECASTING | Fresh GPU neural retraining | **BLOCKED_RESOURCE** | C: free 10.37 GB < 15 GB gate (or RAM < 4 GB) |
| `RV26` | CALIBRATION | Phase 9.18 synthetic calibration reproduced | **PASS** | raw=0.843 platt=0.0345 |
| `RV27` | CALIBRATION | Real Fri-DDoS K=10 ECE=0.4564 documented | **PASS** | 0.4564 |
| `RV28` | CALIBRATION | Calibrator fit_on_test=False enforced | **PASS** | False |
| `RV29` | CALIBRATION | Real Fri-DDoS conformal coverage audited | **PASS** | 3 |
| `RV30` | CALIBRATION | Synthetic calibration NOT claimed as live ops | **PASS** | explicitly separated |
| `RV31` | GENERALIZATION | Mon->Wed PSI stable | **PASS** | 0.0491 |
| `RV32` | GENERALIZATION | Mon->Fri DDoS PSI shift measured | **PASS** | 0.798 |
| `RV33` | GENERALIZATION | Mon->CSE18 severe PSI shift measured | **PASS** | 2.545 |
| `RV34` | GENERALIZATION | External CSE18 negative skill preserved honestly | **PASS** | -20.81% K=10 (DEGRADATION) |
| `RV35` | GENERALIZATION | Fri DDoS K=10 degradation preserved honestly | **PASS** | -6.50% K=10 (DEGRADATION) |
| `RV36` | EARLY_WARNING | Historical episode warning output audited | **PASS** | 12 |
| `RV37` | EARLY_WARNING | Strict causal ordering enforced | **PASS** | no future features |
| `RV38` | EARLY_WARNING | Temporal units kept explicit | **PASS** | relative_window_step |
| `RV39` | EARLY_WARNING | DDoS vs WebAttacks separated | **PASS** | verified |
| `RV40` | EARLY_WARNING | Pre-onset vs late warning separated | **PASS** | verified |
| `RV41` | ABLATION | MAE vs Huber vs MSE ablation verified | **PASS** | 3 TCN runs |
| `RV42` | ABLATION | GRU vs GRU Attention multi-seed compared | **PASS** | 2 arch x 3 seeds |
| `RV43` | ABLATION | Single model vs ensemble compared | **PASS** | equal + val-weighted |
| `RV44` | ABLATION | CPU latency & RSS measured | **PASS** | RSS=387.74 MB |
| `RV45` | ABLATION | GPU VRAM training benchmark | **BLOCKED_RESOURCE** | C: < 15 GB gate |
| `RV46` | INTERVENTION | 08_defensive_intervention exact count | **PASS** | 17959 rows (6129 dups) |
| `RV47` | INTERVENTION | 09_recovery_outcome exact count | **PASS** | 13866 rows (2006 dups) |
| `RV48` | INTERVENTION | Operational interventions honestly 0 | **PASS** | 0 |
| `RV49` | INTERVENTION | Action-conditioned eligibility honest | **INSUFFICIENT_EVIDENCE** | INSUFFICIENT_INTERVENTION_EVIDENCE |
| `RV50` | INTERVENTION | Policy rejections excluded from recovery rate | **PASS** | separated |
| `RV51` | E2E_DEMO | 8-stage Observe->Learn trace executed | **PASS** | 8 |
| `RV52` | E2E_DEMO | No false causal link CIC17->fixture claimed | **PASS** | False |
| `RV53` | E2E_DEMO | Zero host commands executed | **PASS** | 0 |
| `RV54` | E2E_DEMO | Zero attack traffic generated | **PASS** | 0 |
| `RV55` | E2E_DEMO | 14 canonical CyberHeal roles reused | **PASS** | 14 |
| `RV56` | SAFETY | SAFE_MODE=True preserved | **PASS** | True |
| `RV57` | SAFETY | AUTO_RETRAIN_ENABLED=False preserved | **PASS** | False |
| `RV58` | SAFETY | PRODUCTION_PROMOTION_ENABLED=False preserved | **PASS** | False |
| `RV59` | SAFETY | Protected 9/9 artifacts unchanged | **PASS** | 9/9 |
| `RV60` | SAFETY | No raw datasets or secrets in Git manifest | **PASS** | verified |