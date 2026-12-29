# Controlled Experiments A–Z

| ID | Experiment | Status | Evidence |
| --- | --- | --- | --- |
| A | Phase 9.9E metric reconciliation | PASS | docs/v3/phase9_9E_1/ (commit 0fcdf7d) |
| B | Warning calibration | PARTIAL | Fri ECE 0.4564->0.0638 (iso); Wed 2ndHalf remained 0.2692 |
| C | Intervention schema validation | PASS | 11860 validated records |
| D | Recovery outcome schema validation | PASS | 11860 validated outcomes |
| E | Disposable fixture isolation | PASS | all_cleaned_up=True |
| F | No-action control comparison | PASS | 5699 NO_ACTION controls |
| G | Matched intervention comparison | PASS | 41 matched scenario-action groups |
| H | Episode leakage prevention | PASS | cross_split_overlap=0 |
| I | State-only baseline (AC_B2) | PASS | MAE=0.03335 (-50.46%) |
| J | State-and-action Ridge (AC_B3) | PASS | MAE=0.02583 (-16.54%) |
| K | Tree-based model comparison (RF/HGB) | PASS | AC_B4 & AC_B5 evaluated on TEST_SEEN & UNSEEN |
| L | Neural model training eligibility | PASS | CPU eligible; 18/18 runs trained (GPU BLOCKED_RESOURCE) |
| M | Neural checkpoint verification | PASS | 6/6 subprocess reloads OK; best=AC_N4_LSTM MAE=0.01399 |
| N | Shuffled-action negative control | PASS | Shuffled MAE=0.0367 vs real=0.02583 |
| O | Counterfactual estimation | PASS | Matched-state CIs recorded; scoped to fixture/sim |
| P | Recovery time estimation | PASS | Measured ms durations recorded per scenario-action |
| Q | Recovery verification | PASS | SHA-256, JSON schema, SQLite PRAGMA integrity_check |
| R | Rollback validation (F19/F07) | PASS | ROLLED_BACK & checksum mismatch guard verified |
| S | Side-effect evaluation | PASS | Recorded in RecoveryOutcomeRecord & ranking weights |
| T | Uncertainty and abstention | PASS | OOD abstention status=INSUFFICIENT_EVIDENCE |
| U | Unseen scenario generalization (F16,F19) | PARTIAL | Evaluated separately; generalization gap documented |
| V | Digital twin consistency | PASS | overwrites_observed_state=False |
| W | CyberHeal advisory integration | PASS | 14 canonical roles reused |
| X | Guardian authorization safety | PASS | DROP_PRODUCTION_DB rejected UNSUPPORTED_ACTION |
| Y | Universal viewer export fidelity | PASS | Tested via auth-gated UniversalDataViewer export API |
| Z | Resource cleanup and regression integrity | PASS | Temp fixtures removed; legacy cyberheal.db untouched |
