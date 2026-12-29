# Scientific Detection Metrics Report

## Expanded Held-Out Synthetic Fixture Suite (`n = 1030`)

| Metric | Value | Wilson 95% CI |
| --- | ---: | --- |
| TP / FP / FN / TN | `20 / 0 / 0 / 1010` | — |
| Precision | `1.0` | `[0.8389, 1.0]` |
| Recall | `1.0` | `[0.8389, 1.0]` |
| Specificity | `1.0` | `[0.9962, 1.0]` |
| FPR / FNR | `0.0` / `0.0` | — |
| F1 / Balanced Accuracy | `1.0` / `1.0` | — |
| Missing-field check (`n=10`) | `{"INSUFFICIENT_FIELDS": 10}` | Never silent `NO_MATCH` |
| Unsupported rule check | `UNSUPPORTED` | `Piped aggregation expression not supported` |
| Malformed YAML check | `ERROR` | Never silent `NO_MATCH` |

> **Warning:** Synthetic fixture evaluation validates boolean engine semantics only. Production/live detection metrics remain **`INSUFFICIENT_GROUND_TRUTH`**.
