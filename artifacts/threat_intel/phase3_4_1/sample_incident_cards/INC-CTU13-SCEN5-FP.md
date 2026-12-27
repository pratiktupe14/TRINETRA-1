# Incident Card: `INC-CTU13-SCEN5-FP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.118` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-15T16:53:20.931208+00:00` to `2011-08-15T16:58:20.931208+00:00`
- **Calibrated Score:** `30.5272` (Threshold: `1.7284`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `61012`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_unanswered_ratio` | 0.1667 | 0.000 ± 0.100 | +1.7x | +28.5930 | `INCREASES_RISK` | Observed host_unanswered_ratio=0.167 (benign median 0.000, +1.7 MADs) contributes Δscore=+28.5930 (INCREASES_RISK) |
| `pkts_per_sec` | 23.5881 | 3484.321 ± 5079.038 | +0.7x | +1.2906 | `INCREASES_RISK` | Observed pkts_per_sec=23.588 (benign median 3484.321, -0.7 MADs) contributes Δscore=+1.2906 (INCREASES_RISK) |
| `host_fanout_unique_dst` | 15.0000 | 6.000 ± 4.448 | +2.0x | +0.2097 | `INCREASES_RISK` | Observed host_fanout_unique_dst=15.000 (benign median 6.000, +2.0 MADs) contributes Δscore=+0.2097 (INCREASES_RISK) |
| `host_fanout_ratio` | 0.5000 | 0.233 ± 0.148 | +1.8x | +0.1555 | `INCREASES_RISK` | Observed host_fanout_ratio=0.500 (benign median 0.233, +1.8 MADs) contributes Δscore=+0.1555 (INCREASES_RISK) |
| `host_rolling_bytes_mean` | 23495.7676 | 849.217 ± 932.036 | +24.3x | -0.1291 | `DECREASES_RISK` | Observed host_rolling_bytes_mean=23495.768 (benign median 849.217, +24.3 MADs) contributes Δscore=-0.1291 (DECREASES_RISK) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `PERSISTENT`
- **Consecutive Anomalous Windows:** `3`
- **Recent Window Scores:** `[22.0488, 30.4379, 30.5272]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_3_SIMULATED_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)