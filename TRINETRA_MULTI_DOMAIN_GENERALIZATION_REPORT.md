# TRINETRA Phase 6.8.2 — Multi-Domain Generalization & Comparison Report

**Generated:** 2026-12-18 (Phase 6.8.2)  
**Verified Evidence:** `TRINETRA_PHASE6_8_2_EVAL_RAW.json`, `TRINETRA_ADVANCED_WORLD_MODEL_COMPARISON.csv`, `TRINETRA_MULTI_DOMAIN_DATASET_AUDIT.json`

---

## 1. Objective Separation Overview

All splits are explicitly categorized as **development benchmarks** (previously inspected across Phases 6.2–6.6.3; no uninspected virgin dataset partition exists locally). Zero split overlap was enforced via `cic17_strict_p682`, `cse18_day_isolated`, and `ctu13_scenario_isolated`.

| Model | Domain & Split | Obj A: `k=1` MAE (vs Pers) | Obj B: Curr ROC-AUC | Obj B: PR-AUC | Obj B: Platt ECE | Obj B: FPR<=10% Recall | Obj C: `H=300s` AUC |
|---|---|---:|---:|---:|---:|---:|---:|
| **G2_cic17** | CIC-17 `StrictTest_Dev` | `0.4545` (`-5.26%`) | `0.7549` | `0.5818` | `0.0670` | `35.49%` | `N/A` |
| **G2_joint_domain_a** | CIC-17 `StrictTest_Dev` | — (`-7.11%`) | `0.7860` | — | — | `35.79%` | `N/A` |
| **G3_joint_domain_a** | CIC-17 `StrictTest_Dev` | — (`-8.32%`) | **`0.8094`** | **`0.6580`** | — | **`46.61%`** | `N/A` |
| **G2_cse18** | CSE-18 `KnownTest_Dev` | `0.4426` (`-31.13%`) | `0.5556` | — | `0.0988` | **`46.00%`** | `N/A` |
| **G2_joint_domain_a** | CSE-18 `KnownTest_Dev` | `0.3879` (`-14.95%`) | `0.6463` | — | `0.0354` | `11.67%` | `N/A` |
| **G3_joint_domain_a** | CSE-18 `KnownTest_Dev` | `0.3706` (`-9.81%`) | **`0.7006`** | — | **`0.0339`** | `24.00%` | **`0.6664`** *(30s: `0.7584`)* |
| **G3_cse18_transfer** | CSE-18 `KnownTest_Dev` | **`0.3624`** (`-7.39%`) | `0.6809` | — | `0.0340` | `18.67%` | `0.6660` |
| **G2_joint_domain_a** | CSE-18 `UnseenTest_Dev` | — (`-5.35%`) | **`0.5973`** | — | — | `11.81%` | `N/A` |
| **G3_joint_domain_a** | CSE-18 `UnseenTest_Dev` | — (`-4.07%`) | `0.5648` | `0.4791` | `0.2574` | `6.33%` | — |
| **G1 (E2+D2+Platt)** | CSE-18 `UnseenTest_Dev` | `0.3727` (`-1.29%`) | **`0.6175`** | `0.4963` | `0.2661` | `2.66%` | `N/A` |
| **G2_ctu13** | CTU-13 `KnownTest_Dev` | `0.3251` (`-14.96%`) | **`0.6536`** | — | **`0.0690`** | `39.88%` | `N/A` |
| **G3_ctu13** | CTU-13 `KnownTest_Dev` | **`0.3216`** (`-13.71%`) | `0.6296` | — | `0.0701` | **`40.08%`** | `0.4914` *(PR `0.3312`)* |
| **G2_ctu13 / G3_ctu13** | CTU-13 `Murlo_Scen8_Dev` | `-7.79% / -6.82%` | `0.5089 / 0.5048` | `~0.579` *(G3)* | — | `2.34% / 3.12%` | — |

---

## 2. Key Cross-Dataset & Multi-Domain Scientific Findings

1. **Balanced Joint Training (`G3_joint_domain_a`) Helps Both Known Domains Without Destructive Interference:** Compared to single-domain `G2_cic17` (`0.7549`) and `G2_cse18` (`0.5556`), 1:1 balanced joint training with separate scalers, domain affine adapters, and separated forecast heads boosted **CIC-17 to `0.8094` ROC-AUC (`46.6%` recall @ `FPR<=10%`)** and **CSE-18 Known to `0.7006` ROC-AUC** (vs Phase 6.6.3 `0.4606`) with ECE `0.0339`.
2. **Multi-Task Trade-Off on Raw Forecasting (`Objective A`):** Multitask threat/hazard gradients penalized `k=1` Z-MAE vs Persistence (`-5.26%` to `-31.13%`), confirming that dedicated forecast-only models (`Candidate D1`: `+16.8%`, `Candidate C`: `+17.48%`) should stay decoupled from supervised threat classification when future-state reconstruction is the sole priority.
3. **Transfer Fine-Tuning vs Joint Regularization:** `G3_cse18_transfer` improved `CSE-18 Known` forecasting (`k=1` MAE `0.3624`, `-7.39%` vs `-9.81%`) but slightly overfit the `2,835`-row `Feb 14–16` subset on threat classification (`0.6809 -> 0.5325` unseen vs `G3_joint_domain_a` `0.7006 -> 0.5648`).
4. **Unseen Botnet & Cross-Day Infiltration Remain Unsolved:** `CSE-18 UnseenTest_Dev` (`0.5648–0.6175`) and `CTU-13 Murlo Scenario 8` (`0.5048–0.5089`) show genuine domain shift remains too severe for autonomous attack triggering.

![ROC and PR Curves](file:///D:/TRINETRA/TRINETRA-main/artifacts/phase6_8_2_charts/02_roc_and_pr_curves.png)
![Multi-Domain Model Comparison](file:///D:/TRINETRA/TRINETRA-main/artifacts/phase6_8_2_charts/05_multi_domain_model_comparison.png)
