# Scientific Evaluation — Drift, Calibration, Incremental, Federated & P9.9

## Historical Phase 9.9 Reproduction (`HISTORICAL_PREVIOUSLY_EXAMINED`)
- Warning calibration (Fri-DDoS K=10): Brier=`0.3369`, ECE=`0.4564`
- Reconciled classifications: `{"prior_99e_forecasting": "F3", "revised_in_domain_forecasting": "F3 (Wednesday/Thursday positive vs persistence)", "revised_shifted_cross_domain_forecasting": "F1 (negative raw MAE vs persistence on Fri-DDos & CSE18)", "overall_forecasting_conservative": "F2", "early_warning_strict_k10": "W1 (volumetric DDoS strong step ranking, 0/2 strict K=10 pre-onset recall!)", "uncertainty_calibration": "U1 (target ECE <= 0.10 NOT achieved under severe shift without abstention)", "deployment_status": "RESEARCH_ONLY"}`

## Split-Isolated Calibration Experiment (`fit_on_test=False`)
- Raw: Brier=`0.7347`, ECE=`0.8542`
- Logistic (Platt): Brier=`0.0022`, ECE=`0.0265`
- Isotonic: Brier=`0.2556`, ECE=`0.1`
- Split conformal: target=`0.9`, empirical=`0.9`, width=`1.8048`

## Bounded Offline Incremental Learning (`SYNTHETIC_BENCHMARK`)
- Algorithm: `SGDRegressor_partial_fit`, batches=`5`, forgetting_delta_mae=`1.1311`, frozen_task1_mae=`0.9599`, protected_model_modified=`False`

## Local Federated Simulation (`LOCAL_FEDERATED_RESEARCH_SIMULATION`)
| Clients | Rounds | Dropouts | Centralized MAE | FedAvg MAE | Local Mean MAE | Comm Bytes Est | DP Claimed |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 3 | 5 | 1 | 0.0839 | 0.083 | 0.0852 | 1680 | False |
| 5 | 5 | 1 | 0.087 | 0.0815 | 0.0838 | 2800 | False |
| 10 | 5 | 1 | 0.0874 | 0.0817 | 0.0836 | 5600 | False |

## Defensive Intervention & Recovery Dataset Audit
- `08_defensive_intervention`: **17959** JSONL rows across `4` files
- `09_recovery_outcome`: **13866** JSONL rows across `6` files
- Real-world operational interventions: **0**
- Status: **`INSUFFICIENT_INTERVENTION_EVIDENCE`** (`causal_effectiveness_claimed=False`)