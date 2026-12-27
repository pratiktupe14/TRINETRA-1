# TRINETRA Phase 3.2: Clean Evaluation Harness Architecture

**Architecture Specification:** Phase 3.2 Clean Evaluation Engine  
**Module Location:** `src/shield_rca/evaluation/`

---

## 1. Architectural Overview & Component Decoupling

The clean evaluation harness replaces the retired Phase 3.0 evaluation script with a modular, type-safe architecture:

```mermaid
flowchart LR
    RAW[Raw Network Telemetry] --> FP[CleanFeaturePipeline]
    FP --> TD[TelemetryDataset: NO LABELS]
    FP --> GT[EvaluationGroundTruth: ISOLATED]
    TD --> SM[SplitManager: Chronological / Group]
    SM --> IR[CleanInferenceRunner]
    IR --> IP[InferencePredictions: Scores & Alerts]
    IP --> ME[MetricEngine]
    GT --> ME
    ME --> REP[EvaluationReporter]
```

---

## 2. Component Specifications

1. **`dataset_loader.py`:**
   - Defines `TelemetryDataset` and `EvaluationGroundTruth` as disjoint interfaces.
   - Any attempt to include label-derived columns (`label`, `y_true`, `attack`) in `TelemetryDataset` raises an immediate `ValueError`.
2. **`schema_validator.py`:**
   - Validates dimension integrity (280-D), rejects NaNs, Infs, duplicate sample IDs, and non-monotonic timestamps.
3. **`split_manager.py`:**
   - Implements strict chronological splitting (T_train < T_val < T_test) and group holdouts.
   - Enforces boundary isolation so no sequence window spans multiple partitions.
4. **`threshold_manager.py`:**
   - Selects decision thresholds strictly on training/validation partitions or via adaptive baseline calibration.
   - Zero access to final test labels during threshold selection.
5. **`inference_runner.py`:**
   - Consumes only `TelemetryDataset`. Executes the 10 research configurations and produces `InferencePredictions`.
6. **`metric_engine.py`:**
   - Joins predictions and ground truth post-hoc. Computes TP, FP, TN, FN, Precision, Recall, F1, FPR, Specificity, ROC-AUC, PR-AUC, and 95% Wilson score confidence intervals.
