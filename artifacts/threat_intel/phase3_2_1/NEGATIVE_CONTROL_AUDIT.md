# TRINETRA Phase 3.2.1: Negative Control Re-Design & Audit

**Project:** TRINETRA — Predictive Autonomous Cyber Defence System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Audit Phase:** 3.2.1 (Negative Control Audit)  
**Safety Status:** `SAFE_MODE=True` (Strictly Enforced; Read-Only)  
**Date:** 2026-11-24  

---

## 1. Executive Summary

This audit evaluated the negative control methodology employed in TRINETRA Phase 3.2 (`NEGATIVE_CONTROL_RESULTS.csv`). 

Phase 3.2 reported that its label permutation test had passed because "precision collapsed toward dataset prevalence", concluding that no label leakage was present. This audit demonstrates that Phase 3.2's negative control was mathematically incapable of detecting the true failure mode: Config 8 was predicting 100% positive, and an always-positive classifier algebraically yields precision equal to dataset prevalence under any label permutation.

---

## 2. Mathematical Proof of Flaw in Phase 3.2 Permutation Test

Let $y \in \{0, 1\}^N$ denote the ground-truth test labels with $P = \sum_{i=1}^N y_i$ positive samples, and let $\hat{y} \in \{0, 1\}^N$ denote the model predictions.

The empirical precision is defined as:
$$\text{Precision}(y, \hat{y}) = \frac{\sum_{i=1}^N y_i \hat{y}_i}{\sum_{i=1}^N \hat{y}_i}$$

### Case of an Always-Positive Predictor:
In Phase 3.2 Config 8, the model predicted $\hat{y}_i = 1$ for all $i \in \{1, \dots, N\}$.
Substituting $\hat{y}_i = 1$:
$$\text{Precision}(y, \mathbf{1}) = \frac{\sum_{i=1}^N y_i (1)}{\sum_{i=1}^N 1} = \frac{P}{N} \equiv \text{Prevalence}$$

### Under Random Label Permutation:
Let $\tilde{y} = \pi(y)$ be an arbitrary permutation of $y$. Because permutation merely rearranges the order of elements, the sum of positive instances is strictly invariant:
$$\sum_{i=1}^N \tilde{y}_i = \sum_{i=1}^N y_i = P$$

Therefore, for any model predicting all ones:
$$\text{Precision}(\tilde{y}, \mathbf{1}) = \frac{\sum_{i=1}^N \tilde{y}_i}{N} = \frac{P}{N} \equiv \text{Prevalence}$$

### Forensic Conclusion:
The observation that "clean precision (10.54%) equaled permuted precision (10.54%)" in Phase 3.2 was **not evidence of clean statistical isolation**. It was the deterministic consequence of evaluating an always-positive predictor ($alerts = [1, 1, \dots, 1]$). The Phase 3.2 negative control failed to catch the complete collapse of the detector.

---

## 3. Specification of 10 Robust Scientific Negative Controls

To replace the defective label permutation test, the following 10 negative controls are specified:

| Control # | Control Name | Protocol Description | Expected Outcome | Failure Indication |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Always-Positive Baseline** | Set $\hat{y}_i = 1$ for all $i$. | Precision = Prevalence, Recall = 100%, FPR = 100%. | If candidate model matches this profile, model is degenerate. |
| **2** | **Always-Negative Baseline** | Set $\hat{y}_i = 0$ for all $i$. | Precision = 0%, Recall = 0%, FPR = 0%. | If candidate model matches this profile, model is non-functional. |
| **3** | **Prevalence-Only Baseline** | Predict $\hat{y}_i = 1$ with independent probability $p = \text{Prevalence}$. | Precision $\approx p$, Recall $\approx p$, FPR $\approx p$. | If candidate fails to exceed prevalence precision, it learns nothing. |
| **4** | **Uniform Random Baseline** | Generate continuous scores $s_i \sim \mathcal{U}(0, 1)$ independent of features. | ROC-AUC = 0.50, PR-AUC = Prevalence. | If candidate ROC-AUC $\le 0.52$, model has no ranking capability. |
| **5** | **Constant-Score Predictor** | Set $s_i = c$ for all $i$. | Degenerate ROC-AUC (single point); thresholding yields 0% or 100% alerts. | Matches Phase 3.2 single-point PR/ROC curve JSONs. |
| **6** | **Shuffled-Feature Control** | Permute each feature column independently across samples to break cross-feature correlations. | Residual anomaly score should rise; correlation engine should flag out-of-distribution without biased detection. | If candidate maintains attack recall on scrambled features, model relies on leakage. |
| **7** | **Training-Label Permutation** | Permute labels in training partition before threshold calibration or model fitting. | Calibrated thresholds should fail to separate validation classes. | If model trained on scrambled labels predicts validation attacks, pipeline leaks labels. |
| **8** | **Metadata-Only Baseline** | Evaluate predictions using only non-payload fields (`sport`, `dport`, `protocol`, `timestamp`). | Measures how much detection is driven by trivial port memorization rather than temporal telemetry. | If full model performs identically to port lookup, deep model adds zero value. |
| **9** | **Timestamp-Only Baseline** | Predict attacks solely based on time of day (e.g. 14:00–16:00). | Quantifies chronological confounding in test sessions. | Distinguishes temporal correlation from authentic behavioral anomalies. |
| **10** | **Independent Provenance Verification** | Validate IP addresses, session boundaries, and PCAP provenance against official external papers. | Confirms that attack labels correspond to true malicious activities rather than network infrastructure artifacts. | Prevents labeling background university scans as botnet attacks. |

---

## 4. Implementation Guidance for Phase 3.3

In all future evaluation harnesses, negative controls must be executed as **active assertion gates**:
1. If candidate model balanced accuracy equals $50.0\%$ and FPR equals $100.0\%$, the harness must abort with `CRITICAL_EVALUATION_FAILURE: ALWAYS_POSITIVE_COLLAPSE`.
2. If candidate model alerts equal 0 across all test samples, the harness must abort with `CRITICAL_EVALUATION_FAILURE: ALWAYS_NEGATIVE_COLLAPSE`.
3. PR-AUC must always be compared against the horizontal baseline $\text{PR-AUC}_{\text{baseline}} = \text{Prevalence}$. A PR-AUC equal to prevalence must be reported as zero detection skill.
