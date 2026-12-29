# Anomaly Scientific Evaluation

> TRINETRA v3.0 — Phase 9.5.1 | Measured `2026-12-29T08:38:08Z` | `SAFE_MODE=True` | `COLLECTION_DISABLED` default

Evaluated 5 causal methods (`mean`, `median`, `mad`, `ewma`, `p95`) across 10 synthetic scenarios (`400` total points). MAD: `{"denominator": 400, "TP": 16, "FP": 1, "TN": 383, "FN": 0, "precision": 0.9412, "recall": 1.0, "f1": 0.9697, "specificity": 0.9974, "fpr": 0.0026, "balanced_accuracy": 0.9987, "recall_ci95": [0.8064, 1.0], "specificity_ci95": [0.9854, 0.9995], "abstention_rate": 0.2075}`. Synthetic behavioural change detection is strictly separated from operational malicious-activity detection (`INSUFFICIENT_GROUND_TRUTH`).
