# Incident Card: `INC-CTU13-SCEN12-FP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.86.58` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-19T10:37:43.748728+00:00` to `2011-08-19T10:42:43.748728+00:00`
- **Calibrated Score:** `30.2034` (Threshold: `1.7284`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `53672`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_unanswered_ratio` | 0.1667 | 0.000 ± 0.100 | +1.7x | +28.1475 | `INCREASES_RISK` | Observed host_unanswered_ratio=0.167 (benign median 0.000, +1.7 MADs) contributes Δscore=+28.1475 (INCREASES_RISK) |
| `bytes_per_pkt` | 62.0000 | 122.000 ± 75.613 | +0.8x | +2.1943 | `INCREASES_RISK` | Observed bytes_per_pkt=62.000 (benign median 122.000, -0.8 MADs) contributes Δscore=+2.1943 (INCREASES_RISK) |
| `pkts_per_sec` | 0.3311 | 3484.321 ± 5079.038 | +0.7x | +1.0289 | `INCREASES_RISK` | Observed pkts_per_sec=0.331 (benign median 3484.321, -0.7 MADs) contributes Δscore=+1.0289 (INCREASES_RISK) |
| `host_fanout_unique_dst` | 13.0000 | 6.000 ± 4.448 | +1.6x | +0.9908 | `INCREASES_RISK` | Observed host_fanout_unique_dst=13.000 (benign median 6.000, +1.6 MADs) contributes Δscore=+0.9908 (INCREASES_RISK) |
| `host_fanout_ratio` | 0.4333 | 0.233 ± 0.148 | +1.3x | +0.6921 | `INCREASES_RISK` | Observed host_fanout_ratio=0.433 (benign median 0.233, +1.3 MADs) contributes Δscore=+0.6921 (INCREASES_RISK) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `PERSISTENT`
- **Consecutive Anomalous Windows:** `3`
- **Recent Window Scores:** `[22.6256, 30.1291, 30.2034]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_3_SIMULATED_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)