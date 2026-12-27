# Incident Card: `INC-CTU13-SCEN12-FP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.86.58` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-19T10:37:43.748728+00:00` to `2011-08-19T10:42:43.748728+00:00`
- **Calibrated Score:** `30.2034` (Threshold: `1.7168`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `is_ephemeral_sport` | 1.0000 | 0.0000 | 0.0001 | +10000.0x | `ELEVATED_RISK` | Observed is_ephemeral_sport=1.000 elevated above benign median 0.000 (+10000.0 MADs) |
| `host_rolling_bytes_std` | 306584.5000 | 841.2700 | 1247.2668 | +245.1x | `ELEVATED_RISK` | Observed host_rolling_bytes_std=306584.500 elevated above benign median 841.270 (+245.1 MADs) |
| `host_rolling_bytes_mean` | 75064.1016 | 849.2167 | 932.0365 | +79.6x | `ELEVATED_RISK` | Observed host_rolling_bytes_mean=75064.102 elevated above benign median 849.217 (+79.6 MADs) |
| `log_dur` | 0.0295 | 0.0006 | 0.0006 | +48.3x | `ELEVATED_RISK` | Observed log_dur=0.029 elevated above benign median 0.001 (+48.3 MADs) |
| `host_iat_cv` | 3.0681 | 1.5069 | 0.8080 | +1.9x | `ELEVATED_RISK` | Observed host_iat_cv=3.068 elevated above benign median 1.507 (+1.9 MADs) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `PERSISTENT`
- **Consecutive Anomalous Windows:** `3`
- **Recent Window Scores:** `[22.6256, 30.1291, 30.2034]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)