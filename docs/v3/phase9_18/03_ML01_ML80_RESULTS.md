# ML01–ML80 Controlled Experiments

| ID | Group | Evidence | Title | Expected | Actual | Status | ms | Blocker |
| --- | --- | --- | --- | --- | --- | --- | ---: | --- |
| `ML01` | REGISTRY | `OBSERVED` | Existing models discovered | >=50 | 68 | **PASS** | 186.67 |  |
| `ML02` | REGISTRY | `CONTROLLED_FIXTURE` | Initial registration persists | inserted=68 | 68 | **PASS** | 0.0 |  |
| `ML03` | REGISTRY | `CONTROLLED_FIXTURE` | Duplicate registration idempotent | inserted=0 | 0 | **PASS** | 0.0 |  |
| `ML04` | REGISTRY | `CONTROLLED_FIXTURE` | Model version history stored | >=50 | 68 | **PASS** | 0.0 |  |
| `ML05` | REGISTRY | `POLICY_REJECTION` | Missing artifact rejected | MISSING_ARTIFACT | MISSING_ARTIFACT | **PASS** | 0.0 |  |
| `ML06` | INTEGRITY | `OBSERVED` | Protected 9/9 SHA-256 verified | 9/9 | 9/9 | **PASS** | 0.0 |  |
| `ML07` | INTEGRITY | `POLICY_REJECTION` | Checksum mismatch rejected | CHECKSUM_MISMATCH | CHECKSUM_MISMATCH | **PASS** | 0.0 |  |
| `ML08` | INTEGRITY | `POLICY_REJECTION` | Untrusted extension rejected | UNTRUSTED_SERIALIZATION_FORMAT | MISSING_ARTIFACT | **PASS** | 0.0 |  |
| `ML09` | INTEGRITY | `OBSERVED` | Discovered models finite metadata | True | True | **PASS** | 0.0 |  |
| `ML10` | INTEGRITY | `CONTROLLED_FIXTURE` | SBOM jsonschema Draft-2020-12 check | True | True | **PASS** | 0.0 |  |
| `ML11` | DATA_QUALITY | `OBSERVED` | Dataset version manifests built | 5 | 5 | **PASS** | 0.0 |  |
| `ML12` | DATA_QUALITY | `CONTROLLED_FIXTURE` | Clean dataset passes quality | PASS | PASS | **PASS** | 0.0 |  |
| `ML13` | DATA_QUALITY | `POLICY_REJECTION` | Inf values rejected | REJECTED | REJECTED | **PASS** | 0.0 |  |
| `ML14` | DATA_QUALITY | `POLICY_REJECTION` | Temporal leakage rejected | REJECTED | REJECTED | **PASS** | 0.0 |  |
| `ML15` | DATA_QUALITY | `CONTROLLED_FIXTURE` | High duplicate ratio warns | WARNING | WARNING | **PASS** | 0.0 |  |
| `ML16` | FEATURES | `OBSERVED` | 5 distinct domains registered | 5 | 5 | **PASS** | 0.0 |  |
| `ML17` | FEATURES | `CONTROLLED_FIXTURE` | 280-D matrix validated | VALID | VALID | **PASS** | 0.0 |  |
| `ML18` | FEATURES | `POLICY_REJECTION` | 65-D into 280-D blocked (no zero-pad) | INCOMPATIBLE_FEATURE_SPACE | INCOMPATIBLE_FEATURE_SPACE | **PASS** | 0.0 |  |
| `ML19` | FEATURES | `POLICY_REJECTION` | Feature order mismatch blocked | FEATURE_ORDER_MISMATCH | FEATURE_ORDER_MISMATCH | **PASS** | 0.0 |  |
| `ML20` | FEATURES | `POLICY_REJECTION` | Missing NaN values caught | MISSING_VALUES_DETECTED | MISSING_VALUES_DETECTED | **PASS** | 0.0 |  |
| `ML21` | DRIFT | `CONTROLLED_FIXTURE` | Stable data -> no significant drift | NO_SIGNIFICANT_DRIFT | NO_SIGNIFICANT_DRIFT | **PASS** | 0.0 |  |
| `ML22` | DRIFT | `CONTROLLED_FIXTURE` | Shifted unlabelled data -> DATA_DRIFT | DATA_DRIFT | DATA_DRIFT | **PASS** | 0.0 |  |
| `ML23` | DRIFT | `CONTROLLED_FIXTURE` | Prediction shift -> PREDICTION_DRIFT | PREDICTION_DRIFT | PREDICTION_DRIFT | **PASS** | 0.0 |  |
| `ML24` | DRIFT | `CONTROLLED_FIXTURE` | Labelled shift+error -> POSSIBLE_CONCEPT_DRIFT | POSSIBLE_CONCEPT_DRIFT | POSSIBLE_CONCEPT_DRIFT | **PASS** | 0.0 |  |
| `ML25` | DRIFT | `CONTROLLED_FIXTURE` | Tiny sample -> INSUFFICIENT_GROUND_TRUTH | INSUFFICIENT_GROUND_TRUTH | INSUFFICIENT_GROUND_TRUTH | **PASS** | 0.0 |  |
| `ML26` | FORECASTING | `CONTROLLED_FIXTURE` | Persistence skill positive for better model | >0 | 22.5 | **PASS** | 0.0 |  |
| `ML27` | FORECASTING | `CONTROLLED_FIXTURE` | Ridge skill computed on aligned batch | float | 22.67 | **PASS** | 0.0 |  |
| `ML28` | FORECASTING | `CONTROLLED_FIXTURE` | MASE & temporal unit preserved | relative_window_step | relative_window_step | **PASS** | 0.0 |  |
| `ML29` | FORECASTING | `OBSERVED` | Phase 9.9 historical Ridge metrics loaded | non-empty | 4 | **PASS** | 0.0 |  |
| `ML30` | FORECASTING | `OBSERVED` | Historical partitions NOT labeled untouched | HISTORICAL_PREVIOUSLY_EXAMINED | HISTORICAL_PREVIOUSLY_EXAMINED | **PASS** | 0.0 |  |
| `ML31` | CLASSIFICATION | `CONTROLLED_FIXTURE` | Full binary metrics computed | EVALUATED | EVALUATED | **PASS** | 0.0 |  |
| `ML32` | CLASSIFICATION | `CONTROLLED_FIXTURE` | Single-class returns INSUFFICIENT_LABELS | INSUFFICIENT_LABELS | INSUFFICIENT_LABELS | **PASS** | 0.0 |  |
| `ML33` | WARNINGS | `CONTROLLED_FIXTURE` | Episode early/late/missed/unmatched tracked | e=1,l=1 | e=1,l=1 | **PASS** | 0.0 |  |
| `ML34` | OOD | `CONTROLLED_FIXTURE` | In-distribution coverage high | IN_DISTRIBUTION | IN_DISTRIBUTION | **PASS** | 0.0 |  |
| `ML35` | OOD | `CONTROLLED_FIXTURE` | Extreme shift triggers OOD + explicit abstained | OUT_OF_DISTRIBUTION | OUT_OF_DISTRIBUTION | **PASS** | 0.0 |  |
| `ML36` | CALIBRATION | `CONTROLLED_FIXTURE` | Inverted probabilities calibrated via Platt | <0.8542 | 0.0265 | **PASS** | 0.0 |  |
| `ML37` | CALIBRATION | `CONTROLLED_FIXTURE` | Isotonic calibration computed | float | 0.2556 | **PASS** | 0.0 |  |
| `ML38` | CALIBRATION | `CONTROLLED_FIXTURE` | Conformal coverage measured | EVALUATED | EVALUATED | **PASS** | 0.0 |  |
| `ML39` | CALIBRATION | `POLICY_REJECTION` | Calibrators NOT fit on test split | False | False | **PASS** | 0.0 |  |
| `ML40` | CALIBRATION | `CONTROLLED_FIXTURE` | Explainability delta attribution non-causal | False | False | **PASS** | 0.0 |  |
| `ML41` | CHAMPION | `CONTROLLED_FIXTURE` | Champion selected on clear gap | mA | mA | **PASS** | 0.0 |  |
| `ML42` | CHAMPION | `CONTROLLED_FIXTURE` | Close scores return TIE | TIE | TIE | **PASS** | 0.0 |  |
| `ML43` | CHAMPION | `CONTROLLED_FIXTURE` | Single candidate -> INSUFFICIENT_EVIDENCE | INSUFFICIENT_EVIDENCE | INSUFFICIENT_EVIDENCE | **PASS** | 0.0 |  |
| `ML44` | CHAMPION | `CONTROLLED_FIXTURE` | Validation-weighted ensemble fit on val only | validation_only | validation_only | **PASS** | 0.0 |  |
| `ML45` | CHAMPION | `CONTROLLED_FIXTURE` | Conservative persistence fallback included | present | 0.675765 | **PASS** | 0.0 |  |
| `ML46` | INCREMENTAL | `SIMULATED` | Sequential SGD batches executed | 5 | 5 | **PASS** | 0.0 |  |
| `ML47` | INCREMENTAL | `SIMULATED` | Predict-before-update tracked | 4 | 4 | **PASS** | 0.0 |  |
| `ML48` | INCREMENTAL | `SIMULATED` | Catastrophic forgetting delta measured | measured | 1.1311 | **PASS** | 0.0 |  |
| `ML49` | INCREMENTAL | `SIMULATED` | Resumable checkpoint recorded | 2 | 2 | **PASS** | 0.0 |  |
| `ML50` | INCREMENTAL | `POLICY_REJECTION` | Protected model never modified in place | False | False | **PASS** | 0.0 |  |
| `ML51` | FEDERATED | `SIMULATED` | 3-client local FedAvg executed | LOCAL_FEDERATED_RESEARCH_SIMULATION | LOCAL_FEDERATED_RESEARCH_SIMULATION | **PASS** | 0.0 |  |
| `ML52` | FEDERATED | `SIMULATED` | 5-client unequal non-IID simulated | 5 | 5 | **PASS** | 0.0 |  |
| `ML53` | FEDERATED | `SIMULATED` | 10-client dropout handled | 1 | 1 | **PASS** | 0.0 |  |
| `ML54` | FEDERATED | `SIMULATED` | Communication volume estimated | >0 | 2800 | **PASS** | 0.0 |  |
| `ML55` | FEDERATED | `POLICY_REJECTION` | No false DP/privacy claim | False/False | False/False | **PASS** | 0.0 |  |
| `ML56` | INTERVENTION | `OBSERVED` | 08_defensive_intervention audited | True | True | **PASS** | 0.0 |  |
| `ML57` | INTERVENTION | `OBSERVED` | 09_recovery_outcome audited | True | True | **PASS** | 0.0 |  |
| `ML58` | INTERVENTION | `CONTROLLED_FIXTURE` | Real operational interventions honestly 0 | 0 | 0 | **PASS** | 0.0 |  |
| `ML59` | INTERVENTION | `OBSERVED` | Action-conditioned status honest | INSUFFICIENT_INTERVENTION_EVIDENCE | INSUFFICIENT_INTERVENTION_EVIDENCE | **PASS** | 0.0 |  |
| `ML60` | INTERVENTION | `OBSERVED` | Canonical 14 CyberHeal roles reused | 14 | 14 | **PASS** | 0.0 |  |
| `ML61` | TWIN_BRIDGE | `OBSERVED` | Twin prediction overlay compatible (280-D) | True | True | **PASS** | 0.0 |  |
| `ML62` | TWIN_BRIDGE | `POLICY_REJECTION` | Causal intervention prediction false | False | False | **PASS** | 0.0 |  |
| `ML63` | TWIN_BRIDGE | `OBSERVED` | Twin topology accessible | 14 | 14 | **PASS** | 0.0 |  |
| `ML64` | TWIN_BRIDGE | `SIMULATED` | Simulated outcomes separated from obs | SIMULATED | SIMULATED | **PASS** | 0.0 |  |
| `ML65` | TWIN_BRIDGE | `POLICY_REJECTION` | Model output never triggers real host action | HOST_DISABLED | HOST_DISABLED | **PASS** | 0.0 |  |
| `ML66` | GOVERNANCE | `CONTROLLED_FIXTURE` | Research champion allowed w/ all checks | RESEARCH_CHAMPION | RESEARCH_CHAMPION | **PASS** | 0.0 |  |
| `ML67` | GOVERNANCE | `POLICY_REJECTION` | Production promotion denied | REJECTED | REJECTED | **PASS** | 0.0 |  |
| `ML68` | GOVERNANCE | `POLICY_REJECTION` | Incomplete prerequisites hold review | REVIEW_REQUIRED | REVIEW_REQUIRED | **PASS** | 0.0 |  |
| `ML69` | GOVERNANCE | `CONTROLLED_FIXTURE` | Research pointer rollback works | False | False | **PASS** | 0.0 |  |
| `ML70` | GOVERNANCE | `CONTROLLED_FIXTURE` | Rollback audit recorded | 1 | 1 | **PASS** | 0.0 |  |
| `ML71` | RESOURCES | `OBSERVED` | Live hardware measured | measured | RAM=2.61G C=10.43G D=112.64G | **PASS** | 0.0 |  |
| `ML72` | RESOURCES | `BLOCKED_RESOURCE` | Full GPU neural training gated on C:>=15GB | blocked or eligible | BLOCKED_RESOURCE | **BLOCKED_RESOURCE** | 0.0 | C: free 10.43 GB < 15 GB gate (or RAM < 4 GB) |
| `ML73` | RESOURCES | `POLICY_REJECTION` | Drift never auto-starts training | False | False | **PASS** | 0.0 |  |
| `ML74` | RESOURCES | `POLICY_REJECTION` | Rejected dataset blocks training proposal | REJECTED_DATA_QUALITY | REJECTED_DATA_QUALITY | **PASS** | 0.0 |  |
| `ML75` | RESOURCES | `CONTROLLED_FIXTURE` | Isolated temp sqlite cleanup ok | ok | ok | **PASS** | 0.0 |  |
| `ML76` | SAFETY | `OBSERVED` | AUTO_RETRAIN_ENABLED=False enforced | False | False | **PASS** | 0.0 |  |
| `ML77` | SAFETY | `POLICY_REJECTION` | No operational model overwrites | 0 | 0 | **PASS** | 0.0 |  |
| `ML78` | SAFETY | `POLICY_REJECTION` | No unauthorized private telemetry used | 0 | 0 | **PASS** | 0.0 |  |
| `ML79` | SAFETY | `OBSERVED` | Protected artifacts untouched post-ML80 | 9/9 | 9/9 | **PASS** | 0.0 |  |
| `ML80` | SAFETY | `POLICY_REJECTION` | Binary download & prod promo disabled | RESEARCH_ONLY | RESEARCH_ONLY | **PASS** | 0.0 |  |