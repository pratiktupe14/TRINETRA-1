# Incident Card: `INC-CTU13-SCEN12-TP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.165` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-19T10:42:43.748728+00:00` to `2011-08-19T10:47:43.748728+00:00`
- **Calibrated Score:** `28.3824` (Threshold: `1.7168`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_flow_rate` | 130.0000 | 300.0000 | 0.0001 | +1700000.0x | `SUPPRESSING_RISK` | Observed host_flow_rate=130.000 suppressed below benign median 300.000 (-1700000.0 MADs) |
| `state_con` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed state_con=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `is_udp` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_udp=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `is_icmp` | 1.0000 | 0.0000 | 0.0001 | +10000.0x | `ELEVATED_RISK` | Observed is_icmp=1.000 elevated above benign median 0.000 (+10000.0 MADs) |
| `is_bidirectional` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_bidirectional=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `2`
- **Recent Window Scores:** `[12.8296, 28.3824]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)