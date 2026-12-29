# Early-Warning Denominator Audit (`WM_N6_TRANSFORMER_K10`)

| Metric | Fri-DDos Strict `K=10` | Fri-DDos `tol=30` (9.9E) | Thu-WebAttacks Strict `K=10` | Wed Strict `K=10` |
| --- | --- | --- | --- | --- |
| Total / Eligible Episodes | `2/2` | `2/2` | `102/102` | `17/17` |
| Pre-Onset Early Matched | **`0`** | `1` | `5` | `7` |
| Onset / Late Matched | `2` | `1` | `7` | `5` |
| Missed Episodes | `0` | `0` | `90` | `5` |
| Episode Pre-Onset Recall | `0.0` | `0.5` | `0.049` | `0.4118` |
| Total Dedup Warnings | `251` | `251` | `84` | `103` |
| Warning Strict-Interval Precision | `0.7729` | `0.7729` | `0.131` | `0.1553` |
| Warning Matched-Pre Precision | `0.0` | `0.004` | `0.0595` | `0.068` |
| Unmatched Benign Warnings | `56` | `55` | `72` | `88` |
| False Warnings / 1,000 Windows | `18.77` | `18.44` | `24.14` | `29.5` |

- Unlabelled steps (`label not in {0,1}`): `0` across all three sessions.
- One-to-one episode matching verified (`matched_pre_onset + matched_during_attack + missed == eligible_episodes`).
