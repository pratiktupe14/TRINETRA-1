# Incident Card: `INC-CTU13-SCEN11-FP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.118` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-18T15:44:35.087798+00:00` to `2011-08-18T15:49:35.087798+00:00`
- **Calibrated Score:** `29.9102` (Threshold: `1.7168`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `log_tot_pkts` | 2.3979 | 1.0986 | 0.0001 | +12992.8x | `ELEVATED_RISK` | Observed log_tot_pkts=2.398 elevated above benign median 1.099 (+12992.8 MADs) |
| `is_udp` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_udp=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `state_con` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed state_con=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `is_well_known_dport` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_well_known_dport=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `is_bidirectional` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_bidirectional=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `2`
- **Recent Window Scores:** `[13.2039, 29.9102]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)