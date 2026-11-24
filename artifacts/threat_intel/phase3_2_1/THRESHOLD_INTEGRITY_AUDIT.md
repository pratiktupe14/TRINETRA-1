# TRINETRA Phase 3.2.1: Threshold & Metric Integrity Audit

**Project:** TRINETRA — Predictive Autonomous Cyber Defence System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Audit Phase:** 3.2.1 (Threshold & Metric Integrity Audit)  
**Safety Status:** `SAFE_MODE=True` (Strictly Enforced; Read-Only)  
**Date:** 2026-11-24  

---

## 1. Executive Summary

This workstream audited the threshold calibration, score distributions, and metric calculation methodologies utilized in Phase 3.2. 

The audit established that:
1. **Calibration Disconnect:** While `ThresholdManager` calibrated benign percentile thresholds on the training partition without test-label leakage, these thresholds were bypassed by `InferenceRunner.run_configuration()`, which hardcoded fixed internal thresholds and decision rules inside `MultiSignalCorrelationEngine`.
2. **Degenerate Score Distributions:** For Config 8, predictions were produced via categorical logic (`AssessmentCategory.SUSPICIOUS` or `HIGH_CONFIDENCE_THREAT`), yielding binary decisions rather than continuous, rank-ordered probabilities. This resulted in single-point PR/ROC curves with zero threshold-tuning flexibility.
3. **Statistical Flaw in Small-Sample FPR:** In CTU-13 Scenario 10, the negative test sample consisted of only $N_{\text{neg}} = 3$ benign windows. While the observed FPR was $100.0\%$, the 95% Wilson confidence interval is $[43.85\%, 100.00\%]$. Estimating enterprise false alert rates on 3 samples is statistically invalid.
4. **Bayesian Alert Fatigue Reality:** Across all realistic enterprise attack prevalences ($0.1\%$ to $5.0\%$), Config 8 generates between $95,000$ and $99,900$ false alerts per $100,000$ flows, representing fatal operational alert fatigue.

---

## 2. Threshold Calibration vs. Engine Decision Rules

### Architectural Disconnect:
- In `src/shield_rca/evaluation/threshold_manager.py`, thresholds were designed to be calibrated strictly on training/validation partitions (e.g. 95th or 99th percentile of benign residuals).
- In `scripts/run_phase3_2_evaluation.py` and `src/shield_rca/evaluation/inference_runner.py`:
  - Config 8 did not use the calibrated residual threshold.
  - Instead, it passed raw feature means into `engine.correlate_event()`, which used hardcoded internal thresholds:
    - `thresh_high = 0.50` (in `WorldModelSignalAdapter`).
    - `min_suspicious = 2` (in `MultiSignalCorrelationEngine`).
- **Audit Finding:** The principled statistical threshold calibration implemented in `ThresholdManager` was completely bypassed during the evaluation of Config 8.

---

## 3. Bayesian Base-Rate Analysis Across Enterprise Prevalences

In real-world enterprise networks, attack traffic is sparse ($0.1\% \le \text{Prevalence} \le 5.0\%$). Under Bayes' Theorem:
$$\text{PPV} = \frac{\text{TPR} \cdot p}{\text{TPR} \cdot p + \text{FPR} \cdot (1 - p)}, \quad \text{FDR} = 1 - \text{PPV}$$

Below is the audited base-rate operational projection across configurations (reproduced from [BASE_RATE_REANALYSIS.csv](file:///d:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_2_1/BASE_RATE_REANALYSIS.csv)):

| Configuration | Attack Base Rate ($p$) | Recall (TPR) | FPR | Precision (PPV) | False Discovery Rate (FDR) | False Alerts / 100k Flows | Operational Viability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Config 8 (Full Correlation)** | 0.10% | 100.00% | 100.000% | 0.10% | 99.90% | 99,900.0 | **FATAL ALERT COLLAPSE** |
| | 0.50% | 100.00% | 100.000% | 0.50% | 99.50% | 99,500.0 | **FATAL ALERT COLLAPSE** |
| | 1.00% | 100.00% | 100.000% | 1.00% | 99.00% | 99,000.0 | **FATAL ALERT COLLAPSE** |
| | 2.00% | 100.00% | 100.000% | 2.00% | 98.00% | 98,000.0 | **FATAL ALERT COLLAPSE** |
| | 5.00% | 100.00% | 100.000% | 5.00% | 95.00% | 95,000.0 | **FATAL ALERT COLLAPSE** |
| **Config 5 (Behaviour + Temporal)** | 0.10% | 11.17% | 18.514% | 0.06% | 99.94% | 18,495.5 | **UNVIABLE ALERT FATIGUE** |
| | 0.50% | 11.17% | 18.514% | 0.30% | 99.70% | 18,421.4 | **UNVIABLE ALERT FATIGUE** |
| | 1.00% | 11.17% | 18.514% | 0.61% | 99.39% | 18,328.9 | **UNVIABLE ALERT FATIGUE** |
| | 5.00% | 11.17% | 18.514% | 3.08% | 96.92% | 17,588.3 | **UNVIABLE ALERT FATIGUE** |
| **Config 4 (Adaptive Baseline)** | 0.10% | 1.24% | 3.393% | 0.04% | 99.96% | 3,389.6 | **UNVIABLE ALERT FATIGUE** |
| | 1.00% | 1.24% | 3.393% | 0.37% | 99.63% | 3,359.1 | **UNVIABLE ALERT FATIGUE** |
| | 5.00% | 1.24% | 3.393% | 1.89% | 98.11% | 3,223.4 | **UNVIABLE ALERT FATIGUE** |

### Operational Takeaways:
1. **Config 8:** Because FPR is 100%, out of every 100,000 network flows, the security team receives 95,000 to 99,900 false alerts.
2. **Config 5:** With FPR $\approx 18.5\%$, the SOC receives over 18,000 false alarms per 100k flows while catching only $11.2\%$ of attacks.
3. **Config 4:** Offers the lowest FPR ($3.39\%$), but still generates over 3,300 false alarms per 100k flows while missing $98.76\%$ of attacks.

---

## 4. Evaluation Metric Reporting Standards for Phase 3.3

1. **Undefined Metrics:** When $P = 0$ (such as Thursday Infiltration test partition), Recall, ROC-AUC, and PR-AUC must be reported as `N/A`, never as $0.00$ or synthesized numbers.
2. **Confidence Intervals:** Wilson score intervals must always be reported for small-sample denominators. If $N < 30$, metrics must be explicitly flagged as `STATISTICALLY_UNDERPOWERED`.
3. **PR-AUC Baseline:** PR-AUC must always be paired with the random baseline ($P/N$). A PR-AUC within $0.01$ of prevalence must be flagged as having no predictive power.
