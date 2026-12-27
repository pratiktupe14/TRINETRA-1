# Incident Card: `INC-CTU13-SCEN11-TP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.191` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-18T15:49:35.087798+00:00` to `2011-08-18T15:54:35.087798+00:00`
- **Calibrated Score:** `14.6423` (Threshold: `1.7168`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_flow_rate` | 27.5024 | 300.0000 | 0.0001 | +2724975.8x | `SUPPRESSING_RISK` | Observed host_flow_rate=27.502 suppressed below benign median 300.000 (-2724975.8 MADs) |
| `log_tot_pkts` | 8.2890 | 1.0986 | 0.0001 | +71904.2x | `ELEVATED_RISK` | Observed log_tot_pkts=8.289 elevated above benign median 1.099 (+71904.2 MADs) |
| `state_con` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed state_con=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `is_icmp` | 1.0000 | 0.0000 | 0.0001 | +10000.0x | `ELEVATED_RISK` | Observed is_icmp=1.000 elevated above benign median 0.000 (+10000.0 MADs) |
| `is_udp` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_udp=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `2`
- **Recent Window Scores:** `[2.2069, 14.6423]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)