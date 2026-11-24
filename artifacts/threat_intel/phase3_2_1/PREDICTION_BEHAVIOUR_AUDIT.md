# TRINETRA Phase 3.2.1: Prediction Behaviour & Degeneracy Audit

**Project:** TRINETRA — Predictive Autonomous Cyber Defence System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Audit Phase:** 3.2.1 (Prediction Behaviour & Degeneracy Audit)  
**Safety Status:** `SAFE_MODE=True` (Strictly Enforced; Read-Only)  
**Date:** 2026-11-24  

---

## 1. Executive Summary

This workstream audited the empirical prediction outputs of all 10 research configurations evaluated in Phase 3.2. By cross-examining the recomputed confusion matrices ([CONFUSION_MATRIX_RECOMPUTATION.csv](file:///d:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_2_1/CONFUSION_MATRIX_RECOMPUTATION.csv)), ground-truth class balances, and alert rates, this audit conclusively establishes that:

1. **Config 8 ("Full Research Correlation") is a degenerate Always-Positive Predictor:** Across all three evaluation sessions (Botnet, Infiltration, CTU-13), Config 8 predicted `alert = 1` for **100.0% of all samples**, yielding an empirical False Positive Rate (FPR) of **100.0%**.
2. **Configs 1, 2, 7, 9, and 10 are degenerate Always-Negative Predictors:** Across all three sessions, these configurations predicted `alert = 0` for **100.0% of all samples**, yielding zero alerts, zero True Positives, and 0% Recall.
3. **The CTU-13 F1 Score of 99.75% Is a Mathematical Illusion:** In CTU-13 Scenario 10, the test partition had 597 attacks and only 3 benign samples (99.50% attack prevalence). An always-positive classifier naturally achieves 99.50% precision, 100% recall, and 99.75% F1 on this partition despite classifying 100% of benign samples as attacks ($FPR = 3/3 = 100.0\%$).

---

## 2. Recomputed Prediction Behaviour Across Research Configurations

Below is the audited performance matrix across the three evaluation sessions:

### Session A: Friday-Morning (Botnet) — Total Test Samples = 3,822 ($P = 403$, $N = 3,419$, Prevalence = 10.54%)

| Configuration | Pred (+) | Pred (-) | TP | TN | FP | FN | Recall | FPR | Precision | Balanced Acc | Diagnostic Classification |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Config 1: World Model Only** | 0 | 3,822 | 0 | 3,419 | 0 | 403 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 2: Sentinel Only** | 0 | 3,822 | 0 | 3,419 | 0 | 403 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 3: Temporal Signal Only** | 679 | 3,143 | 45 | 2,785 | 634 | 358 | 11.17% | 18.54% | 6.63% | 46.32% | Non-Trivial (Severe FP) |
| **Config 4: Adaptive Baseline Only** | 121 | 3,701 | 5 | 3,303 | 116 | 398 | 1.24% | 3.39% | 4.13% | 48.92% | Low Sensitivity (FPR=3.4%) |
| **Config 5: Behaviour + Temporal** | 678 | 3,144 | 45 | 2,786 | 633 | 358 | 11.17% | 18.51% | 6.64% | 46.33% | Non-Trivial (Severe FP) |
| **Config 6: Behaviour + Baseline** | 121 | 3,701 | 5 | 3,303 | 116 | 398 | 1.24% | 3.39% | 4.13% | 48.92% | Low Sensitivity (FPR=3.4%) |
| **Config 7: World Model + Temporal** | 0 | 3,822 | 0 | 3,419 | 0 | 403 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 8: Full Research Correlation** | **3,822** | **0** | **403** | **0** | **3,419** | **0** | **100.00%** | **100.00%** | **10.54%** | **50.00%** | **ALWAYS-POSITIVE DEFECT** |
| **Config 9: Full Correlation w/o WM** | 0 | 3,822 | 0 | 3,419 | 0 | 403 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 10: Simple Statistical Baseline** | 0 | 3,822 | 0 | 3,419 | 0 | 403 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |

---

### Session B: Thursday-Infil (Infiltration) — Total Test Samples = 5,772 ($P = 0$, $N = 5,772$, Prevalence = 0.00%)

| Configuration | Pred (+) | Pred (-) | TP | TN | FP | FN | Recall | FPR | Precision | Balanced Acc | Diagnostic Classification |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Config 1: World Model Only** | 0 | 5,772 | 0 | 5,772 | 0 | 0 | N/A | 0.00% | 0.00% | 100.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 2: Sentinel Only** | 0 | 5,772 | 0 | 5,772 | 0 | 0 | N/A | 0.00% | 0.00% | 100.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 3: Temporal Signal Only** | 1,233 | 4,539 | 0 | 4,539 | 1,233 | 0 | N/A | 21.36% | 0.00% | 78.64% | Severe False Positives |
| **Config 4: Adaptive Baseline Only** | 131 | 5,641 | 0 | 5,641 | 131 | 0 | N/A | 2.27% | 0.00% | 97.73% | Moderate False Positives |
| **Config 5: Behaviour + Temporal** | 1,232 | 4,540 | 0 | 4,540 | 1,232 | 0 | N/A | 21.34% | 0.00% | 78.66% | Severe False Positives |
| **Config 6: Behaviour + Baseline** | 131 | 5,641 | 0 | 5,641 | 131 | 0 | N/A | 2.27% | 0.00% | 97.73% | Moderate False Positives |
| **Config 7: World Model + Temporal** | 0 | 5,772 | 0 | 5,772 | 0 | 0 | N/A | 0.00% | 0.00% | 100.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 8: Full Research Correlation** | **5,772** | **0** | **0** | **0** | **5,772** | **0** | **N/A** | **100.00%** | **0.00%** | **0.00%** | **ALWAYS-POSITIVE DEFECT** |
| **Config 9: Full Correlation w/o WM** | 0 | 5,772 | 0 | 5,772 | 0 | 0 | N/A | 0.00% | 0.00% | 100.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 10: Simple Statistical Baseline** | 0 | 5,772 | 0 | 5,772 | 0 | 0 | N/A | 0.00% | 0.00% | 100.00% | **ALWAYS-NEGATIVE DEFECT** |

---

### Session C: CTU-13 Scenario 10 — Total Test Samples = 600 ($P = 597$, $N = 3$, Prevalence = 99.50%)

| Configuration | Pred (+) | Pred (-) | TP | TN | FP | FN | Recall | FPR | Precision | Balanced Acc | Diagnostic Classification |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Config 1: World Model Only** | 0 | 600 | 0 | 3 | 0 | 597 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 2: Sentinel Only** | 0 | 600 | 0 | 3 | 0 | 597 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 3: Temporal Signal Only** | 2 | 598 | 0 | 1 | 2 | 597 | 0.00% | 66.67% | 0.00% | 16.66% | Severe Miss + Severe FP |
| **Config 4: Adaptive Baseline Only** | 450 | 150 | 447 | 0 | 3 | 150 | 74.87% | 100.00% | 99.33% | 37.44% | Severe FP Collapse |
| **Config 5: Behaviour + Temporal** | 2 | 598 | 0 | 1 | 2 | 597 | 0.00% | 66.67% | 0.00% | 16.66% | Severe Miss + Severe FP |
| **Config 6: Behaviour + Baseline** | 450 | 150 | 447 | 0 | 3 | 150 | 74.87% | 100.00% | 99.33% | 37.44% | Severe FP Collapse |
| **Config 7: World Model + Temporal** | 0 | 600 | 0 | 3 | 0 | 597 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 8: Full Research Correlation** | **600** | **0** | **597** | **0** | **3** | **0** | **100.00%** | **100.00%** | **99.50%** | **50.00%** | **ALWAYS-POSITIVE DEFECT** |
| **Config 9: Full Correlation w/o WM** | 0 | 600 | 0 | 3 | 0 | 597 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Config 10: Simple Statistical Baseline** | 0 | 600 | 0 | 3 | 0 | 597 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |

---

## 3. Dissection of Specific Benchmark Anomalies

### 1. Friday-Morning Botnet (Precision: 10.54%, Recall: 100%, FPR: 100%)
- **Test Set Composition:** 403 attack windows, 3,419 benign windows ($N_{\text{total}} = 3,822$).
- **Dataset Prevalence:** $403 / 3,822 = 0.105442$ ($10.5442\%$).
- **Observed Predictions:** 3,822 alerts out of 3,822 samples.
- **Analysis:**
  Because Config 8 predicts 100% positive, its True Positives equal total positives ($TP = 403$), its False Positives equal total negatives ($FP = 3,419$), and its False Negatives equal zero ($FN = 0$).
  $$\text{Recall} = \frac{403}{403 + 0} = 100.0\%$$
  $$\text{Precision} = \frac{403}{403 + 3,419} = \frac{403}{3,822} = 10.5442\% \equiv \text{Prevalence}$$
  $$\text{FPR} = \frac{3,419}{3,419 + 0} = 100.0\%$$
- **Verdict:** Config 8 possesses **zero discriminatory power**. Its 10.54% precision is not a reflection of machine-learned signal correlation; it is the mathematical identity that an all-positive classifier has precision exactly equal to dataset prevalence.

### 2. CTU-13 Scenario 10 (Precision: 99.50%, Recall: 100%, F1: 99.75%, FPR: 100%)
- **Test Set Composition:** 597 attack windows, 3 benign windows ($N_{\text{total}} = 600$).
- **Dataset Prevalence:** $597 / 600 = 0.995000$ ($99.50\%$).
- **Observed Predictions:** 600 alerts out of 600 samples.
- **Analysis:**
  An always-positive classifier on this partition yields:
  $$TP = 597, \quad FP = 3, \quad TN = 0, \quad FN = 0$$
  $$\text{Precision} = \frac{597}{600} = 99.50\%, \quad \text{Recall} = \frac{597}{597} = 100.0\%$$
  $$F1 = \frac{2 \cdot 0.995 \cdot 1.0}{0.995 + 1.0} = 99.75\%$$
  $$\text{FPR} = \frac{3}{3 + 0} = 100.0\%$$
- **Verdict:** Reporting an F1 score of 99.75% as evidence of successful botnet detection was a severe methodological distortion. A trivial coin toss that always lands on heads achieves 99.75% F1 on this test partition while having a 100% False Positive Rate. Furthermore, evaluating FPR on a sample of $N=3$ negative instances has zero statistical reliability (95% Wilson confidence interval $[0.438, 1.000]$).

---

## 4. Summary of Detection Degeneracy

| Configuration | Prediction Nature | Practical Utility |
| :--- | :--- | :--- |
| **Config 8 (Full Research Correlation)** | Predicts 100% Positive ($FPR = 100\%$) | **Completely Unusable** (Floods SOC with 100,000 alerts per 100,000 flows). |
| **Configs 1, 2, 7, 9, 10** | Predicts 100% Negative ($TPR = 0\%$) | **Completely Unusable** (Completely blind to attacks; zero detection). |
| **Configs 3 & 5 (Temporal)** | Predicts 17%–21% Positive | High False Positive Rate ($18.5\% \le FPR \le 21.4\%$), marginal recall ($11.2\%$). |
| **Configs 4 & 6 (Adaptive Baseline)** | Predicts 2%–3% Positive | Controlled FPR ($2.3\% \le FPR \le 3.4\%$), but near-zero recall on botnet ($1.2\%$). |
