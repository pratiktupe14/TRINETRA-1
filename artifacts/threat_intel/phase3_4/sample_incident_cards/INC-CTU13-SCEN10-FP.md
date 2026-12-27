# Incident Card: `INC-CTU13-SCEN10-FP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.59` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-18T14:46:29.146156+00:00` to `2011-08-18T14:51:29.146156+00:00`
- **Calibrated Score:** `30.7100` (Threshold: `1.7168`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `state_con` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed state_con=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `is_bidirectional` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_bidirectional=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `is_ephemeral_sport` | 1.0000 | 0.0000 | 0.0001 | +10000.0x | `ELEVATED_RISK` | Observed is_ephemeral_sport=1.000 elevated above benign median 0.000 (+10000.0 MADs) |
| `is_udp` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_udp=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `is_tcp` | 1.0000 | 0.0000 | 0.0001 | +10000.0x | `ELEVATED_RISK` | Observed is_tcp=1.000 elevated above benign median 0.000 (+10000.0 MADs) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `PERSISTENT`
- **Consecutive Anomalous Windows:** `55`
- **Recent Window Scores:** `[29.4453, 27.3056, 29.7645, 16.2383, 19.1791, 28.515, 29.0776, 28.5867, 29.5068, 29.0621, 30.0489, 30.3033, 27.3637, 24.8748, 30.5155, 28.9996, 29.399, 26.6293, 29.7691, 29.0764, 29.9951, 30.039, 25.7136, 30.5089, 30.6543, 30.6835, 30.6243, 30.7045, 29.2152, 26.6327, 30.4476, 28.9619, 30.5483, 23.166, 30.3284, 28.671, 24.7565, 30.172, 30.3999, 29.6409, 29.2573, 28.1208, 29.9815, 29.4433, 29.4272, 28.0871, 29.0408, 30.1252, 26.954, 21.6736, 26.3838, 30.4961, 22.9054, 30.6694, 30.71]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)