# Incident Card: `INC-CTU13-SCEN12-TP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.165` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-19T10:42:43.748728+00:00` to `2011-08-19T10:47:43.748728+00:00`
- **Calibrated Score:** `28.3824` (Threshold: `1.7284`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `59244`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_unanswered_ratio` | 0.2333 | 0.000 ± 0.100 | +2.3x | +26.8333 | `INCREASES_RISK` | Observed host_unanswered_ratio=0.233 (benign median 0.000, +2.3 MADs) contributes Δscore=+26.8333 (INCREASES_RISK) |
| `host_fanout_ratio` | 0.6000 | 0.233 ± 0.148 | +2.5x | +6.1819 | `INCREASES_RISK` | Observed host_fanout_ratio=0.600 (benign median 0.233, +2.5 MADs) contributes Δscore=+6.1819 (INCREASES_RISK) |
| `host_rolling_bytes_mean` | 263354.5938 | 849.217 ± 932.036 | +50.0x | -1.9676 | `DECREASES_RISK` | Observed host_rolling_bytes_mean=263354.594 (benign median 849.217, +50.0 MADs) contributes Δscore=-1.9676 (DECREASES_RISK) |
| `host_fanout_unique_dst` | 18.0000 | 6.000 ± 4.448 | +2.7x | +1.9356 | `INCREASES_RISK` | Observed host_fanout_unique_dst=18.000 (benign median 6.000, +2.7 MADs) contributes Δscore=+1.9356 (INCREASES_RISK) |
| `log_src_bytes` | 4.2627 | 4.407 ± 0.220 | +0.7x | +1.7219 | `INCREASES_RISK` | Observed log_src_bytes=4.263 (benign median 4.407, -0.7 MADs) contributes Δscore=+1.7219 (INCREASES_RISK) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `2`
- **Recent Window Scores:** `[12.8296, 28.3824]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)