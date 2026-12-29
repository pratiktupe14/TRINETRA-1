# 09 — Dataset Training Readiness

| Materialized Stage | Rows | Dim | Sessions | Non-Mono Sessions | Pos / Neg | Checkpoint Hash (16) | Ready |
|---|---:|---:|---:|---:|---|---|---|
| `stage_a_cic2017_280d` | 283,052 | 280 | 8 | 0 | 82,396 / 200,656 | `2afe03ca719e5680` | `True` |
| `stage_b_cse2018_30sbins_280d` | 10,569 | 280 | 10 | 0 | 2,474 / 8,095 | `f9ba84602bdb637e` | `True` |
| `stage_c_ctu13_65d` | 15,802 | 65 | 13 | 0 | 7,026 / 8,776 | `fd5515b25a897774` | `True` |

Legacy `78-D` flow, `18-D` packet, `280-D` state, and `65-D` CTU-13 contracts preserved untouched. No retraining executed during Phase 9.9A.
