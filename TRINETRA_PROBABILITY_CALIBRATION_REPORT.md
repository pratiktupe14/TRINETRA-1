# TRINETRA — Phase 6.4 Probability Calibration & Uncertainty Reliability Report

**Source Verification:** `src/shield_rca/world_model/probability_calibration.py`, `TRINETRA_MULTI_MODEL_FUSION_EVALUATION.json`, `TRINETRA_RISK_INTELLIGENCE_COMPARISON.csv`, `TRINETRA_RISK_CALIBRATION_CURVES.png`.

---

## 1. Probability Calibration Comparison (300s Pre-Onset Hazard)

All calibrators (`Temperature`, `Platt`, `Isotonic`, `F3_MoE_DomainSpecificPlatt`) were fit exclusively on held-out calibration splits (`cse18_calib`, `ctu13_calib`) and evaluated out-of-sample across test benchmarks:

| Test Split | Method | Brier Score ($\downarrow$) | NLL ($\downarrow$) | ECE ($\downarrow$) | MCE ($\downarrow$) | Mean Pred vs Base Rate |
|---|---|---:|---:|---:|---:|---|
| **`cse18_known_test`** (`n=1,412`, rate=`0.0496`) | Uncalibrated `E3` | 0.047676 | 0.201466 | 0.017003 | 0.238158 | 0.0666 vs 0.0496 |
| | Temperature | 0.047477 | 0.201800 | 0.014109 | 0.204823 | 0.0363 vs 0.0496 |
| | **Platt** | **0.047412** | **0.201117** | 0.013553 | 0.139499 | 0.0364 vs 0.0496 |
| | **Isotonic** | 0.047551 | 0.212728 | **0.012848** | **0.012848** | 0.0367 vs 0.0496 |
| | `F3_MoE` (Domain Platt) | 0.050257 | 0.222379 | 0.053931 | 0.108600 | 0.0549 vs 0.0496 |
| **`cse18_unseen_test`** (`n=1,992`, rate=`0.0251`) | Uncalibrated `E3` | 0.025723 | 0.131265 | 0.036958 | 0.037094 | 0.0620 vs 0.0251 |
| | **Temperature** | 0.024446 | **0.117195** | 0.007948 | 0.007948 | 0.0330 vs 0.0251 |
| | Platt | 0.024477 | 0.117619 | 0.008770 | 0.008770 | 0.0339 vs 0.0251 |
| | **Isotonic** | **0.024401** | 0.117773 | **0.006881** | **0.006881** | 0.0320 vs 0.0251 |
| | `F3_MoE` (Domain Platt) | 0.024843 | 0.120323 | 0.010957 | 0.220889 | 0.0361 vs 0.0251 |
| **`ctu13_known_test`** (`n=670`, rate=`0.3090`) | Uncalibrated `E3` | 0.263879 | 0.721131 | 0.216326 | 0.257640 | 0.5253 vs 0.3090 |
| | Temperature | 0.262539 | 0.718394 | 0.214201 | 0.347244 | 0.5232 vs 0.3090 |
| | **Platt** | **0.231518** | **0.656219** | **0.105983** | 0.396514 | 0.4064 vs 0.3090 |
| | Isotonic | 0.262409 | 0.762627 | 0.206580 | 0.674748 | 0.3944 vs 0.3090 |
| | `F3_MoE` (Domain Platt) | 0.251115 | 0.707120 | 0.186903 | 0.428968 | 0.4079 vs 0.3090 |
| **`ctu13_murlo_holdout`** (`n=101`, rate=`0.2871`) | Uncalibrated `E3` | 0.245428 | 0.683948 | 0.202655 | 0.286331 | 0.4898 vs 0.2871 |
| | **Platt** | 0.210431 | 0.609414 | **0.125271** | 0.528442 | 0.3450 vs 0.2871 |
| | Isotonic | 0.241413 | 0.703488 | 0.204492 | 0.769231 | 0.2482 vs 0.2871 |
| | **`F3_MoE` (Domain Platt)** | **0.205081** | **0.603914** | 0.126672 | 0.450730 | 0.1907 vs 0.2871 |
| **`ctu13_unseen_test`** (`n=25`, rate=`0.8000`) | Uncalibrated `E3` | **0.239976** | **0.673012** | **0.291037** | **0.323538** | 0.5090 vs **0.8000** |
| | Platt | 0.332202 | 0.863644 | 0.423286 | 0.451370 | 0.3767 vs **0.8000** |

---

## 2. Current-Attack Calibration Gains (Fusion `F1–F3` vs Raw Experts)

From `TRINETRA_RISK_INTELLIGENCE_COMPARISON.csv`:
- **`cse18_known_test` current attack:** Deep `E3` ECE `0.1604` (NLL `0.8857`) & `HistGBDT` ECE `0.2617` (NLL `0.9836`) improved to **`F1_Weighted` ECE `0.0706` (NLL `0.4557`)** and **`F3_MoE` ECE `0.1027` (NLL `0.4604`)**.
- **`cic17_known_test` current attack:** `Deep_E` ECE `0.0976` (NLL `0.5076`) improved to **`F2_GBDT` ECE `0.0166` (Brier `0.0883`, NLL `0.2929`)**.
- **`ctu13_known_test` current attack:** `HistGBDT` ECE `0.4935` / `Deep_E` ECE `0.4280` improved to **`F3_MoE` ECE `0.0867` (NLL `0.6712`)**.

---

## 3. Multi-Horizon Calibration & Monotonicity Verification

Verified across `30s -> 60s -> 120s -> 300s` cumulative hazards on all eligible pre-onset splits (`strict_preonset_roc_auc == roc_auc_all`, confirming zero ongoing-attack contamination inside `elig_multi`):
- **Monotonic Mean Hazard Probabilities (`30s < 60s < 120s < 300s`):**
  - `cse18_known_test`: `0.0140 -> 0.0188 -> 0.0237 -> 0.0364` (ECE `0.0039`–`0.0136`)
  - `cse18_unseen_test`: `0.0143 -> 0.0188 -> 0.0234 -> 0.0339` (ECE `0.0088`–`0.0138`)
  - `ctu13_known_test`: `0.0182 -> 0.0437 -> 0.0755 -> 0.4064`
  - `ctu13_murlo_holdout`: `0.0148 -> 0.0353 -> 0.0613 -> 0.3450`

---

## 4. Scientific Lessons Learned
1. **Parametric Platt Scaling Generalizes Better Under Finite Calibration Samples:** While Isotonic regression achieved slightly lower ECE on large uniform `cse18` (`0.0069`), it noticeably overfit `ctu13_calib` (`n=264`), degrading `ctu13_known_test` MCE (`0.6747`) and `ctu13_murlo_holdout` NLL (`0.7035` vs `0.6094` for Platt).
2. **Base-Rate Shift Limitation (`ctu13_unseen_test`):** When unseen target prevalence (`0.80`) diverges sharply from calibration prevalence (`0.41`), post-hoc base-rate recalibration under-predicts positive priors (`ECE 0.291 -> 0.423`). Domain-shift-aware prior adaptation remains an open Phase 6.5 direction.
