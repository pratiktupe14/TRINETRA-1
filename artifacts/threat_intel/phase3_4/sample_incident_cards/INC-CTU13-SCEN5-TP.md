# Incident Card: `INC-CTU13-SCEN5-TP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.165` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-15T16:53:20.931208+00:00` to `2011-08-15T16:58:20.931208+00:00`
- **Calibrated Score:** `30.6674` (Threshold: `1.7168`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_flow_rate` | 40.0000 | 300.0000 | 0.0001 | +2600000.0x | `SUPPRESSING_RISK` | Observed host_flow_rate=40.000 suppressed below benign median 300.000 (-2600000.0 MADs) |
| `log_dur` | 0.0532 | 0.0006 | 0.0006 | +88.0x | `ELEVATED_RISK` | Observed log_dur=0.053 elevated above benign median 0.001 (+88.0 MADs) |
| `host_iat_mean` | 0.0171 | 0.0006 | 0.0008 | +19.7x | `ELEVATED_RISK` | Observed host_iat_mean=0.017 elevated above benign median 0.001 (+19.7 MADs) |
| `host_iat_std` | 0.0226 | 0.0012 | 0.0017 | +12.6x | `ELEVATED_RISK` | Observed host_iat_std=0.023 elevated above benign median 0.001 (+12.6 MADs) |
| `host_fanout_ratio` | 0.5000 | 0.2333 | 0.1483 | +1.8x | `ELEVATED_RISK` | Observed host_fanout_ratio=0.500 elevated above benign median 0.233 (+1.8 MADs) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `2`
- **Recent Window Scores:** `[1.7739, 30.6674]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)