# Incident Card: `INC-CTU13-SCEN10-TP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.209` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-18T14:56:29.146156+00:00` to `2011-08-18T15:01:29.146156+00:00`
- **Calibrated Score:** `29.8891` (Threshold: `1.7168`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_flow_rate` | 6.4251 | 300.0000 | 0.0001 | +2935749.0x | `SUPPRESSING_RISK` | Observed host_flow_rate=6.425 suppressed below benign median 300.000 (-2935749.0 MADs) |
| `state_con` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed state_con=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `host_unanswered_ratio` | 1.0000 | 0.0000 | 0.0001 | +10000.0x | `ELEVATED_RISK` | Observed host_unanswered_ratio=1.000 elevated above benign median 0.000 (+10000.0 MADs) |
| `is_icmp` | 1.0000 | 0.0000 | 0.0001 | +10000.0x | `ELEVATED_RISK` | Observed is_icmp=1.000 elevated above benign median 0.000 (+10000.0 MADs) |
| `is_udp` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_udp=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `10`
- **Recent Window Scores:** `[2.9042, 4.8632, 0.4994, 0.9366, 1.0794, 17.7326, 18.6395, 10.0597, 15.5019, 6.1262, 1.5089, 1.5315, 1.5563, 1.4961, 0.6932, 23.2784, 15.4176, 29.8891]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)