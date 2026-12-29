# Detection Evaluation Audit (Before vs After Evaluator Fix)

| Metric | Phase 9.3 (Loose Evaluator) | Phase 9.3.1 (Strict 6-State Evaluator) |
| --- | ---: | ---: |
| Events evaluated | `12` (`8` pos / `4` benign) | `12` (`8` pos / `4` benign) |
| Raw rule matches | `8` | **`3`** |
| Alerts created | `8` | **`3`** |
| True Positives (event) | `3` (incl. GUP.exe FP!) | **`2`** (clean hits only) |
| False Positives (event) | `0` | **`0`** |
| False Negatives (event) | `5` | **`6`** |
| True Negatives (event) | `4` | **`4`** |
| Precision / Recall | `1.000` / `0.375` | **`1.0`** / **`0.25`** |
| Duplicate Pass Created / Dedup | `0` / `14` | **`0` / `5`** |

**6-State Rule×Event Evaluation Histogram (Phase 9.3.1):** `{"MATCH": 3, "NO_MATCH": 985, "INSUFFICIENT_FIELDS": 131, "UNSUPPORTED": 153, "ERROR": 0, "NOT_EVALUATED": 648}`
