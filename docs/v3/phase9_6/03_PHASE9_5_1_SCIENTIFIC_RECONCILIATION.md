# Phase 9.5.1 Scientific Reconciliation

> TRINETRA v3.0 — Phase 9.6 | Measured `2026-12-29T08:56:33Z` | `SAFE_MODE=True` | `COLLECTION_DISABLED` default

{
  "total_observations": 400,
  "labelled_observations": 400,
  "warmup_observations": 80,
  "missing_observations": 3,
  "abstained_observations": 83,
  "eligible_evaluated_observations": 317,
  "evaluation_coverage": 0.7925,
  "abstention_rate": 0.2075,
  "end_to_end_metrics_n400": {
    "denominator": 400,
    "TP": 16,
    "FP": 1,
    "TN": 383,
    "FN": 0,
    "precision": 0.9412,
    "recall": 1.0,
    "f1": 0.9697,
    "specificity": 0.9974,
    "fpr": 0.0026,
    "balanced_accuracy": 0.9987,
    "recall_ci95": [
      0.8064,
      1.0
    ],
    "specificity_ci95": [
      0.9854,
      0.9995
    ]
  },
  "conditional_evaluated_metrics_n317": {
    "denominator": 317,
    "TP": 16,
    "FP": 1,
    "TN": 300,
    "FN": 0,
    "precision": 0.9412,
    "recall": 1.0,
    "f1": 0.9697,
    "specificity": 0.9967,
    "fpr": 0.0033,
    "balanced_accuracy": 0.9983,
    "recall_ci95": [
      0.8064,
      1.0
    ],
    "specificity_ci95": [
      0.9814,
      0.9994
    ]
  },
  "explanation": "Phase 9.5.1 reported abstained=83 (80 warm-up across 10 scenarios + 3 None values in S09) and included those 83 abstentions as pred=0 in the n=400 confusion matrix (TP=16, FP=1, TN=383, FN=0). Excluding abstentions gives n=317 evaluated observations (TP=16, FP=1, TN=300, FN=0, specificity=0.9967, fpr=0.0033).",
  "legacy_65d_status": "INCOMPATIBLE_FEATURE_SPACE \u2014 65-D native CTU-13 temporal extension requires 31-D chronological Argus stream plus historical rolling aggregates; zero-padding disabled.",
  "ctu13_first_100k_note": "Initial 100,000 CTU-13 Scenario 1 rows contain 0 BOTNET labels (1,133 NORMAL, 98,867 BACKGROUND); malicious detection metrics are NOT computed on zero-positive slices."
}
