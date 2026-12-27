# Incident Card: `INC-CTU13-SCEN11-FP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.118` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-18T15:44:35.087798+00:00` to `2011-08-18T15:49:35.087798+00:00`
- **Calibrated Score:** `29.9102` (Threshold: `1.7284`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `56399`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_unanswered_ratio` | 0.2667 | 0.000 ± 0.100 | +2.7x | +28.3461 | `INCREASES_RISK` | Observed host_unanswered_ratio=0.267 (benign median 0.000, +2.7 MADs) contributes Δscore=+28.3461 (INCREASES_RISK) |
| `pkts_per_sec` | 71.0788 | 3484.321 ± 5079.038 | +0.7x | +4.0027 | `INCREASES_RISK` | Observed pkts_per_sec=71.079 (benign median 3484.321, -0.7 MADs) contributes Δscore=+4.0027 (INCREASES_RISK) |
| `host_fanout_ratio` | 0.7667 | 0.233 ± 0.148 | +3.6x | -0.4442 | `DECREASES_RISK` | Observed host_fanout_ratio=0.767 (benign median 0.233, +3.6 MADs) contributes Δscore=-0.4442 (DECREASES_RISK) |
| `host_rolling_bytes_mean` | 1015.4333 | 849.217 ± 932.036 | +0.2x | -0.2784 | `DECREASES_RISK` | Observed host_rolling_bytes_mean=1015.433 (benign median 849.217, +0.2 MADs) contributes Δscore=-0.2784 (DECREASES_RISK) |
| `host_rolling_src_ratio_mean` | 0.5968 | 0.360 ± 0.100 | +2.4x | -0.2466 | `DECREASES_RISK` | Observed host_rolling_src_ratio_mean=0.597 (benign median 0.360, +2.4 MADs) contributes Δscore=-0.2466 (DECREASES_RISK) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `2`
- **Recent Window Scores:** `[13.2039, 29.9102]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)