# TRINETRA — Phase 6.3 Multi-Horizon & Unseen Attack Generalization Report

**Date:** 2026-12-17  
**Workspace:** `D:\TRINETRA\TRINETRA-main`  
**Source Data:** [TRINETRA_ADVANCED_PREDICTIVE_EVALUATION.json](file:///d:/TRINETRA/TRINETRA-main/TRINETRA_ADVANCED_PREDICTIVE_EVALUATION.json)

---

## 1. Multi-Horizon Pre-Onset Performance (`H = 30s, 60s, 120s, 300s`)

All active/ongoing attack bins (`bin_label > 0` or inside `[onset, end]`) are strictly excluded. Thresholds for operational FPR/FA-per-hour are frozen on independent calibration benign percentiles (`calib`).

### A. `CSE-CIC-IDS2018` (`KnownTest`: 7 events; `UnseenTest`: 5 events — Infiltration & Botnet)

| Model & Split | Horizon | Elig (`Pos`) | ROC-AUC | PR-AUC (`Lift`) | Recall @ 1% / 2% / 5% FPR | Event Det @2% (`Med Lead`) | FA / hr (`Calib Thr`) | Platt ECE (`Brier`) | Shuffled NegCtrl AUC |
|---|---|---:|---:|---:|---|---|---|---|---:|
| **`E2_domain_aware_ep1`** (`Known`) | `30s` | `1417 (7)` | `0.6858` | `0.0802 (16.24x)` | `14.3% / 14.3% / 14.3%` | `1/7` (`30.0s`) | `0.00` | `0.0196 (0.0053)` | `0.4126` |
| **`E2_domain_aware_ep1`** (`Known`) | `120s` | `1417 (28)` | `0.6167` | `0.1052 (5.32x)` | `10.7% / 14.3% / 14.3%` | `1/7` (`120.0s`) | `0.00` | `0.0062 (0.0194)` | `0.5133` |
| **`E2_domain_aware_ep1`** (`Known`) | `300s` | `1412 (70)` | `0.6753` | `0.1203 (2.43x)` | `5.7% / 10.0% / 12.9%` | `2/7` (`240.0s`) | `0.00` | `0.0224 (0.0475)` | `0.5022` |
| **`E2_domain_aware_ep1`** (`Unseen`) | `60s` | `2007 (10)` | **`0.7032`** | `0.0503 (10.1x)` | `10.0% / 10.0% / 30.0%` | `1/5` (`60.0s`) | `0.00` | `0.0200 (0.0054)` | `0.4377` |
| **`E2_domain_aware_ep1`** (`Unseen`) | `120s` | `2007 (20)` | **`0.7003`** | `0.0428 (4.30x)` | `5.0% / 5.0% / 25.0%` | `1/5` (`60.0s`) | `0.00` | `0.0159 (0.0101)` | `0.5628` |
| **`E2_domain_aware_ep1`** (`Unseen`) | `300s` | `1992 (50)` | **`0.6973`** | `0.0674 (2.69x)` | `4.0% / 10.0% / 20.0%` | `2/5` (`255.0s`) | `0.00` | `0.0019 (0.0245)` | `0.5797` |
| **`E3_focal_cse18`** (`Known`) | `30s` | `1417 (7)` | `0.6878` | `0.0127 (2.57x)` | `0.0% / 0.0% / 14.3%` | `0/7` (—) | `0.00` | `0.0063 (0.0050)` | `0.5304` |
| **`E3_focal_cse18`** (`Known`) | `300s` | `1412 (70)` | `0.6710` | `0.1074 (2.17x)` | `7.1% / 8.6% / 12.9%` | `2/7` (`300.0s`) | `6.62` | `0.0137 (0.0472)` | `0.5247` |
| **`E3_wbce_cse18`** (`Unseen`) | `300s` | `1992 (50)` | `0.6552` | `0.0522 (2.08x)` | `2.0% / 4.0% / 12.0%` | `2/5` (`135.0s`) | `0.00` | `0.0107 (0.0246)` | `0.4845` |
| **`E1_cic17_fusion`** (`ZeroShot->CSE18`) | `300s` | `1412 (70)` | `0.6801` | `0.0838 (1.69x)` | `1.4% / 2.9% / 5.7%` | `2/7` (`195.0s`) | `2.41` | `0.8522 (0.7726)` | `0.5181` |

- **Comparison vs Baselines on `CSE-18` `H=300s`:**
  - `KnownTest`: `LogisticRegression_CausalRel` (`0.3466`), `HistGBDT_CausalRel` (`0.3858`), `Candidate D2` (`0.5035`) vs **`E2_ep1` (`0.6753`)** and **`E3_focal` (`0.6710`)**.
  - `UnseenTest`: `LogisticRegression_CausalRel` (`0.6458`), `HistGBDT_CausalRel` (`0.6892`), `Candidate D2` (`0.5641`) vs **`E2_ep1` (`0.6973`)**.

### B. `CTU-13 Domain B (65-D)` (`Known`: 21 events; `Unseen Dev`: 2 events; **`Fresh Untouched Murlo Scen 8`**: 3 events)

| Model & Split | Horizon | Elig (`Pos`) | ROC-AUC | PR-AUC (`Lift`) | Recall @ 1% / 2% / 5% FPR | Event Det @2% (`Med Lead`) | FA / hr | Platt ECE (`Brier`) |
|---|---|---:|---:|---:|---|---|---|---|
| **`E3_wbce_ctu13`** (`Known`) | `300s` | `670 (207)` | `0.4662` | `0.3031 (0.98x)` | `1.0% / 3.4% / 6.8%` | `6/21` (`195.0s`) | `8.03` | `0.1289 (0.2374)` |
| **`E3_wbce_ctu13`** (`Unseen Dev`) | `300s` | `25 (20)` | `0.6800` | `0.9102 (1.14x)` | `40.0% / 40.0% / 40.0%` | `2/2` (`270.0s`) | `0.00` | `0.4038 (0.3158)` |
| **`E3_focal_ctu13`** (`Unseen Dev`) | `300s` | `25 (20)` | `0.7700` | `0.9306 (1.16x)` | `40.0% / 45.0% / 50.0%` | `2/2` (`225.0s`) | `0.00` | `0.5397 (0.4035)` |
| **`E3_wbce_ctu13`** (`Fresh Murlo`) | `30s` | `101 (3)` | `0.5748` | `0.0452 (1.52x)` | `0.0% / 0.0% / 0.0%` | `0/3` (—) | `0.00` | `0.0171 (0.0291)` |
| **`E3_wbce_ctu13`** (`Fresh Murlo`) | `120s` | `101 (12)` | `0.5852` | `0.1400 (1.18x)` | `0.0% / 0.0% / 0.0%` | `0/3` (—) | `0.00` | `0.0656 (0.1085)` |
| **`E3_wbce_ctu13`** (`Fresh Murlo`) | `300s` | `101 (29)` | `0.5292` | `0.2859 (1.00x)` | `0.0% / 0.0% / 0.0%` | `0/3` (—) | `3.33` | `0.1196 (0.2132)` |
| **`HistGBDT_CausalRel`** (`Fresh Murlo`) | `300s` | `101 (29)` | **`0.6442`** | **`0.3689`** | — | — | — | — |

---

## 2. Generalization Conclusions & Negative Controls

1. **`CIC-IDS2017` Unseen Attack Family (`ProtoC_Unseen`) & Benign Stress Control:** Because `archive.zip` lacks flow timestamps, only current-window detection and state forecasting apply: `E1_cic17_fusion` achieved **`+16.38%`** forecasting gain over Persistence, **`0.8512` current-attack ROC-AUC**, and **`0.81%` (`0.0081`)** false alert rate on `7,936` pure-benign `Monday-WorkingHours` windows.
2. **Label-Shuffled Negative Controls:** Across large splits (`N >= 670`), shuffled label ROC-AUCs fell tightly around random chance (`0.4126–0.5833`), confirming zero label leakage.
3. **Why Pre-Onset Target (`ROC-AUC >= 0.75`) Was Not Met:** Both `CSE-18` (~9 training events total across 3 days) and `CTU-13` (5 training scenarios, severe covariate shift across distinct botnet families and `Murlo` zero-event recall at 2% FPR) lack sufficient distinct pre-onset event transitions in benign 30s macro bins to support reliable >`0.75` early-warning classification.
