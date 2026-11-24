# TRINETRA Phase 3.2.1: Repository and Artifact Forensic Audit

**Project:** TRINETRA — Predictive Autonomous Cyber Defence System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Audit Phase:** 3.2.1 (Forensic Audit & Benchmark Integrity)  
**Safety Status:** `SAFE_MODE=True` (Strictly Enforced; Read-Only)  
**Date:** 2026-11-24  

---

## 1. Executive Summary

This forensic audit evaluated the code, artifacts, configurations, and data persistence of TRINETRA Phase 3.2. The primary objective was to determine whether the archived Phase 3.2 deliverables permit independent reproduction of reported benchmark results, and whether the code architecture is free of data leakage and operational defects.

### Key Audit Findings:
1. **Raw Predictions Not Retained:** No raw continuous anomaly scores or binary prediction arrays were archived in `artifacts/threat_intel/phase3_2/`. Only aggregate confusion matrix counts and single-point ROC/PR curve coordinates were saved. The original benchmark cannot be reproduced from archived artifacts alone without full re-execution.
2. **Software Modularity Is Solid, Runner Binding Is Defective:** The evaluation infrastructure in `src/shield_rca/evaluation/` (`dataset_loader.py`, `schema_validator.py`, `schema_registry.py`, `split_manager.py`) is well-designed and strictly enforces data separation. However, `CleanInferenceRunner.run_configuration()` contains fatal logical bugs in how features and dummy IP metadata are passed to the correlation engine.
3. **Degenerate PR/ROC Curves:** The archived JSON files in `artifacts/threat_intel/phase3_2/PR_ROC_CURVES/` contain exactly one point (`(fpr=0, tpr=0)` and `(precision=prevalence, recall=1.0)`). They do not represent continuous threshold-varying curves, but degenerate single-decision points.

---

## 2. Inventory of Inspected Artifacts & Source Code

| Component / Artifact | Path | Status | Finding |
| :--- | :--- | :---: | :--- |
| **Clean Evaluation Harness** | `src/shield_rca/evaluation/` | Present | Properly separates `TelemetryDataset` and `EvaluationGroundTruth`. |
| **Multi-Signal Engine** | `src/shield_rca/threat_intel/` | Present | Contains core fusion logic, but signal thresholds and inputs were mismatched. |
| **Adaptive Baseline Calibrator** | `src/shield_rca/calibration/` | Present | Implements robust MAD with scale floors and rollback. |
| **Evaluation Entry Point** | `scripts/run_phase3_2_evaluation.py` | Present | Executes evaluation, but slices unrepresentative windows for CTU-13. |
| **Inference Runner** | `src/shield_rca/evaluation/inference_runner.py` | Defective | Passes raw feature mean into residual input; uses hardcoded dummy IP `"192.168.10.50"`. |
| **Confusion Matrices** | `artifacts/threat_intel/phase3_2/CONFUSION_MATRICES/` | Present | 3 JSON files containing aggregate metric summaries; raw predictions absent. |
| **PR/ROC Curve Files** | `artifacts/threat_intel/phase3_2/PR_ROC_CURVES/` | Degenerate | 3 JSON files containing 1 curve point each. |
| **Ablation Results** | `artifacts/threat_intel/phase3_2/FEATURE_ABLATION_RESULTS.csv` | Present | Contains aggregate ablation metrics reflecting always-positive behavior. |
| **Negative Control Results** | `artifacts/threat_intel/phase3_2/NEGATIVE_CONTROL_RESULTS.csv` | Defective | Evaluated label permutation against always-positive predictions. |
| **Data Manifest** | `artifacts/threat_intel/phase3_2/EVALUATION_DATA_MANIFEST.json` | Inaccurate Path | Pointed CTU-13 to non-existent `D:\software download\...` path instead of `D:\TRINETRA\file\...`. |

---

## 3. Forensic Evaluation of Raw Prediction Persistence

A standard scientific requirement for benchmark validation is that model inferences (continuous scores and binary decisions) must be saved alongside sample identifiers and timestamps.

### Audit Determination:
In `artifacts/threat_intel/phase3_2/`:
- **Continuous score arrays:** NOT ARCHIVED (0 files).
- **Binary prediction arrays:** NOT ARCHIVED (0 files).
- **Sample ID prediction joins:** NOT ARCHIVED (0 files).

The archived JSON files (`friday_morning_(botnet)_confusion_matrices.json`, etc.) contain only aggregated summary metrics (`tp`, `fp`, `tn`, `fn`, `precision`, `recall`). 

> [!CAUTION]
> **Scientific Finding:** Because raw prediction arrays were discarded at execution time, Phase 3.2's reported benchmark metrics cannot be verified or audited post-hoc from the archived artifacts alone. Any post-hoc verification requires full end-to-end re-execution of the inference script.

---

## 4. Source-Code Structural Defect Analysis

### Defect 1: Raw Feature Mean Passed as Predictive Residual (Inference Runner)
In `src/shield_rca/evaluation/inference_runner.py` (lines 274–281):
```python
assessment = engine.correlate_event(
    target_ip="192.168.10.50",
    aggregate_residual=float(np.mean(features[i])),
    sentinel_detected=sent_hit,
    sentinel_confidence=sent_conf,
    syn_ack_ratio=float(syn_ack_ratios[i]),
    flows_per_sec=float(flow_rates[i]),
)
```
- `features[i]` is a 280-dimensional unnormalized state vector containing raw network counters (flow durations in microseconds, byte counts, packet rates).
- The arithmetic mean `np.mean(features[i])` is typically in the range of $50.0$ to $50,000.0$.
- `WorldModelSignalAdapter` evaluates residuals against a high-severity threshold of $0.50$.
- Passing $500.0$ into `aggregate_residual` causes Signal A to evaluate to `SeverityLevel.HIGH`, `is_anom = True`, and `score = 1.0` on **100% of all network flows**.

### Defect 2: Shared Dummy IP Triggering Artificial Temporal Persistence
- In line 275, every sample across all sessions was evaluated with the hardcoded target IP `"192.168.10.50"`.
- `TemporalProgressionAdapter` tracks persistence on a per-entity basis using `entity_key=target_ip`.
- Because every sample was attributed to `"192.168.10.50"`, the temporal history buffer saw continuous, unending anomalies.
- By window 3, Signal C evaluated to `is_anom = True` on **100% of all subsequent network flows**.

### Defect 3: Two-Signal Minimum Corroboration Trigger
- `MultiSignalCorrelationEngine._assess_signals()` specifies:
  `elif num_corroborating >= self.min_suspicious:` (where `min_suspicious = 2`), assign `AssessmentCategory.SUSPICIOUS`.
- Because Signal A was anomalous on 100% of samples and Signal C was anomalous on 100% of samples, `num_corroborating >= 2` was satisfied on **100% of samples**.
- `alerts[i]` was set to `1` for every single sample in Config 8.

---

## 5. Conclusion & Recommendations

The Phase 3.2 evaluation harness structure represents clean software engineering, but was rendered completely invalid during execution by:
1. Passing raw unnormalized feature means into a normalized residual input.
2. Hardcoding a single dummy IP that artificially saturated the temporal persistence tracker.
3. Discarding raw sample-level prediction arrays from disk.
