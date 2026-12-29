# Distribution Shift PSI Audit (Active Cols = 221)

| Comparison | Active Cols | Mean PSI | Max PSI | Cols >= 0.25 | Status |
| --- | --- | --- | --- | --- | --- |
| Mon_to_Wed | 221 | 0.0491 | 0.8474 | 2 | STABLE |
| Mon_to_Fri_DDos | 221 | 0.798 | 2.5103 | 162 | SIGNIFICANT_SHIFT |
| Mon_to_CSE18 | 221 | 2.545 | 7.8257 | 207 | SIGNIFICANT_SHIFT |

**Finding:** `Mon->Wed` is `STABLE` (`0.0491`), whereas `Mon->Fri_DDos` (`0.798`, `162/221` shifted columns) and `Mon->CSE18` (`2.545`, `207/221` shifted columns) exhibit severe shift — directly explaining why raw forecasting MAE degraded vs persistence on those sessions while remaining competitive on Wednesday.
