# Incident Card: `INC-CTU13-SCEN5-TP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.165` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-15T16:53:20.931208+00:00` to `2011-08-15T16:58:20.931208+00:00`
- **Calibrated Score:** `30.6674` (Threshold: `1.7284`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `59815`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_unanswered_ratio` | 0.7000 | 0.000 ± 0.100 | +7.0x | +28.6839 | `INCREASES_RISK` | Observed host_unanswered_ratio=0.700 (benign median 0.000, +7.0 MADs) contributes Δscore=+28.6839 (INCREASES_RISK) |
| `host_fanout_ratio` | 0.8667 | 0.233 ± 0.148 | +4.3x | +0.8475 | `INCREASES_RISK` | Observed host_fanout_ratio=0.867 (benign median 0.233, +4.3 MADs) contributes Δscore=+0.8475 (INCREASES_RISK) |
| `host_fanout_unique_dst` | 26.0000 | 6.000 ± 4.448 | +4.5x | +0.5171 | `INCREASES_RISK` | Observed host_fanout_unique_dst=26.000 (benign median 6.000, +4.5 MADs) contributes Δscore=+0.5171 (INCREASES_RISK) |
| `bytes_per_pkt` | 62.0000 | 122.000 ± 75.613 | +0.8x | +0.3911 | `INCREASES_RISK` | Observed bytes_per_pkt=62.000 (benign median 122.000, -0.8 MADs) contributes Δscore=+0.3911 (INCREASES_RISK) |
| `host_iat_std` | 0.0051 | 0.001 ± 0.100 | 0.0x | +0.1690 | `INCREASES_RISK` | Observed host_iat_std=0.005 (benign median 0.001, +0.0 MADs) contributes Δscore=+0.1690 (INCREASES_RISK) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `2`
- **Recent Window Scores:** `[1.7739, 30.6674]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)