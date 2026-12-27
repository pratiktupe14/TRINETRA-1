# Incident Card: `INC-CTU13-SCEN10-FP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.59` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-18T14:46:29.146156+00:00` to `2011-08-18T14:51:29.146156+00:00`
- **Calibrated Score:** `30.7100` (Threshold: `1.7284`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `1235189`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_unanswered_ratio` | 0.3333 | 0.000 ± 0.100 | +3.3x | +28.2338 | `INCREASES_RISK` | Observed host_unanswered_ratio=0.333 (benign median 0.000, +3.3 MADs) contributes Δscore=+28.2338 (INCREASES_RISK) |
| `bytes_per_pkt` | 62.0000 | 122.000 ± 75.613 | +0.8x | +0.1606 | `INCREASES_RISK` | Observed bytes_per_pkt=62.000 (benign median 122.000, -0.8 MADs) contributes Δscore=+0.1606 (INCREASES_RISK) |
| `host_fanout_unique_dst` | 15.0000 | 6.000 ± 4.448 | +2.0x | +0.1560 | `INCREASES_RISK` | Observed host_fanout_unique_dst=15.000 (benign median 6.000, +2.0 MADs) contributes Δscore=+0.1560 (INCREASES_RISK) |
| `log_src_bytes` | 4.1431 | 4.407 ± 0.220 | +1.2x | +0.0931 | `INCREASES_RISK` | Observed log_src_bytes=4.143 (benign median 4.407, -1.2 MADs) contributes Δscore=+0.0931 (INCREASES_RISK) |
| `log_tot_bytes` | 4.1431 | 5.994 ± 0.844 | +2.2x | +0.0611 | `INCREASES_RISK` | Observed log_tot_bytes=4.143 (benign median 5.994, -2.2 MADs) contributes Δscore=+0.0611 (INCREASES_RISK) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `PERSISTENT`
- **Consecutive Anomalous Windows:** `55`
- **Recent Window Scores:** `[29.4453, 27.3056, 29.7645, 16.2383, 19.1791, 28.515, 29.0776, 28.5867, 29.5068, 29.0621, 30.0489, 30.3033, 27.3637, 24.8748, 30.5155, 28.9996, 29.399, 26.6293, 29.7691, 29.0764, 29.9951, 30.039, 25.7136, 30.5089, 30.6543, 30.6835, 30.6243, 30.7045, 29.2152, 26.6327, 30.4476, 28.9619, 30.5483, 23.166, 30.3284, 28.671, 24.7565, 30.172, 30.3999, 29.6409, 29.2573, 28.1208, 29.9815, 29.4433, 29.4272, 28.0871, 29.0408, 30.1252, 26.954, 21.6736, 26.3838, 30.4961, 22.9054, 30.6694, 30.71]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_3_SIMULATED_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)