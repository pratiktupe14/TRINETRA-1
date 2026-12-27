# TRINETRA — Phase 6.4 Candidate E2 Completion & Checkpoint Selection Report

**Experiment:** `E2_domain_aware_joint` (`DomainAwarePredictiveWorldModel`, 384,405 parameters, Joint Domain A 280-D `d3_domain_sep`)  
**Hardware:** NVIDIA GeForce RTX 3050 Laptop GPU (`6 GB` VRAM, ~`38.1 MB` peak allocated VRAM, FP32, `batch_size=64`, `grad_accum=4`)  
**Preservation Status:** Epoch-1 checkpoint preserved independently at `artifacts/world_model/candidates/candidate_e/E2_domain_aware_joint_ep1_baseline/` (`sha256: d8d24416f1cfcc549d6b7897fa82ebaaaf9d73bfabd0f1f0d7cef38f92c8f1f3`). Completed run stored under `E2_domain_aware_joint/` (`UNPROMOTED`).

---

## 1. Epoch-by-Epoch Training Trajectory (Epochs 1–8 of 18, Early Stopped)

Resumed cleanly from persisted optimizer, scheduler, RNG, and early-stopping state (`patience=5`) until early stopping triggered after Epoch 8:

| Epoch | Train Loss | Joint `val_loss` | `val_huber` (Forecast) | `val_hazard` (CSE-18) | LR | `is_best` | Samples/s | VRAM (MB) |
|---:|---:|---:|---:|---:|---:|:---:|---:|---:|
| **1 (ep1 baseline)** | 0.352611 | 0.267145 | 0.221597 | **0.038458** | 3.00e-04 | `True` | 584.5 | 36.57 |
| 2 | 0.246740 | 0.267927 | 0.215118 | 0.048336 | 3.00e-04 | `False` | 478.7 | 38.09 |
| **3 (completed best)** | **0.223511** | **0.266260** | 0.211158 | 0.057574 | 3.00e-04 | **`True`** | 554.5 | 38.09 |
| 4 | 0.211725 | 0.274482 | 0.207292 | 0.064083 | 3.00e-04 | `False` | 1978.2 | 38.09 |
| 5 | 0.205094 | 0.270411 | 0.207030 | 0.069427 | 3.00e-04 | `False` | 1623.6 | 38.09 |
| 6 | 0.204566 | 0.270857 | 0.205892 | 0.072527 | 1.50e-04 | `False` | 1600.5 | 38.09 |
| 7 | 0.194637 | 0.273527 | 0.204605 | 0.076478 | 1.50e-04 | `False` | 1573.9 | 38.09 |
| 8 (`EARLY_STOPPED`) | 0.191732 | 0.275939 | **0.203778** | 0.079715 | 1.50e-04 | `False` | 1965.5 | 38.09 |

- **Best Joint Checkpoint (`E2_completed`, Epoch 3):** `best_val_loss = 0.266260`, `sha256: 615a95cf41e37d9a247674aec5d3222eb696ec83cc2a2b114df2f49cf24704c3`.

---

## 2. Independent Validation Comparison (`cse18_val_es`, Never Test AUC) & Downstream Diagnostics

Evaluated strictly on `cse18_val_es` (`n=1,432`, `elig_h300=1,273`) for checkpoint selection analysis, plus downstream development benchmark observations:

| Metric / Split | `E2_ep1_baseline` (Ep 1) | `E2_completed` (Ep 3 Best Joint Loss) | Interpretation |
|---|---:|---:|---|
| **`cse18_val_es` Current Attack ROC-AUC** | **0.661836** | 0.404437 | Ep-1 outperforms on validation current-attack discrimination |
| **`cse18_val_es` 300s Hazard ROC-AUC** | **0.568196** | 0.564725 | Essentially tied on validation hazard, slightly favoring Ep-1 |
| **Joint `val_loss` (`d3_domain_sep`)** | 0.267145 | **0.266260** | Joint loss favors Ep-3 due to CIC-17 `val_huber` dominance |
| **`cse18_known_test` H=300s Hazard ROC-AUC** | 0.675314 `[0.612, 0.733]` | **0.684426** `[0.624, 0.740]` | Minor gain on Known CSE-18 (`PR-AUC`: 0.1203 -> **0.1465**) |
| **`cse18_unseen_test` H=300s Hazard ROC-AUC** | **0.697291** `[0.625, 0.776]` | 0.622461 `[0.535, 0.705]` | Unseen hazard degrades after Epoch 1 |
| **`cic17_known_test` Current ROC-AUC** | **0.765500** | 0.756205 | Slight overfitting on `val_loss` minimum vs ep-1 |

---

## 3. Root-Cause Scientific Finding & Preservation Decision

1. **Multi-Task Sample Imbalance Causes Validation Objective Mismatch:** `d3_domain_sep` validation contains `21,130` CIC-17 windows vs `1,432` CSE-18 windows (`93.7%` vs `6.3%`). While CIC-17 state forecasting loss (`val_huber`: `0.2216 -> 0.2038`) improved monotonically across Epochs 1–8, **CSE-18 validation hazard loss (`val_hazard`) degraded monotonically (`0.0385 -> 0.0797`)**.
2. **Governance Rule Enforced:** Because `E2_completed` did **not** outperform `E2_ep1_baseline` on `cse18_val_es` threat discrimination (`0.4044` vs `0.6618`) or `cse18_val_es` hazard ROC-AUC (`0.5647` vs `0.5682`), **BOTH `E2_ep1_baseline` AND `E2_completed` are preserved and reported independently**, with neither promoted. Future domain-aware joint training should select checkpoints via per-domain Pareto validation or domain-balanced hazard validation weighting rather than scalar unweighted sum loss.
