# Experiments A–Z

| ID | Experiment | Status | Evidence |
| --- | --- | --- | --- |
| A | Complete 57-run inventory reconciliation | PASS | 57 models registered |
| B | All retained checkpoint reloads | PASS | 18/18 Phase 9.9F subprocess reloads OK |
| C | Dataset evidence reconciliation | PASS | 1050 + 810 = 1860 |
| D | Independent episode accounting | PASS | 600 unique episode groups |
| E | Unseen scenario generalization | PARTIAL | LOSO CV completed; gap documented |
| F | Scenario shortcut evaluation | PASS | Zero scenario/fixture IDs in 30-D encoder |
| G | Action ablation | PASS | State-only 0.03335 vs State+Action 0.02583 |
| H | Shuffled control evaluation | PASS | Shuffled outcome MAE=0.02861 |
| I | Strict forecast horizon validation | PASS | Fri-DDos K=10 strict pre-onset recall 0/2 preserved |
| J | Calibration reliability | PARTIAL | Fri ECE 0.0638, Thu 0.0914, Wed_2nd 0.2692 |
| K | Distribution-shift detection | PASS | SEVERE_SHIFT triggers ABSTAINED packet |
| L | Uncertainty-based abstention | PASS | uncertainty > 0.35 triggers INVESTIGATE |
| M | Unified evidence contracts | PASS | prevent_circular_promotion enforced |
| N | Model registry compatibility | PASS | Zero-padding rejected on incompatible contracts |
| O | Prediction expiration | PASS | Expired pred_exp_03 ABSTAINED |
| P | Digital twin consistency | PASS | Predicted never overwrites OBSERVED |
| Q | Interactive workflow creation | PASS | Validated in Phase 9.10.1 |
| R | Guardian rejection | PASS | HTTP 403 BLOCKED_BY_ENVIRONMENT |
| S | Approval and revocation | PASS | Validated in Phase 9.10.1 |
| T | Fixture-only execution | PASS | Isolated temp dir enforced |
| U | Independent recovery verification | PASS | VerifierAgent separate from Executor |
| V | Rollback and integrity verification | PASS | Verified S24 & S25 |
| W | Workflow restart and resume | PASS | SQLite WAL persistence verified |
| X | Universal export fidelity | PASS | Auth-gated export API |
| Y | Resource and performance measurements | PASS | RSS=357.62MB |
| Z | Protected artifact verification | PASS | 9/9 MATCHED |
