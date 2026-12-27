# Incident Card: `INC-CIC-THURSDAY-INFIL-FP`
**Domain:** `TRINETRA_Canonical_280D` | **Target Entity:** `MacroWindow_926` | **Confidence:** `MEDIUM`

## 1. Incident Overview
- **Window Interval:** `1970-01-04T05:10:00+00:00` to `1970-01-04T05:15:00+00:00`
- **Calibrated Score:** `0.7771` (Threshold: `0.6239`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_CANONICAL_280D`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `world_model_residual` | 0.7771 | 1.0000 | 0.5000 | +0.0x | `SUPPRESSING_RISK` | Channel world_model_residual produced tail surprise 0.78x above benign validation baseline |
| `adaptive_baseline_distance` | 0.6217 | 1.0000 | 0.5000 | +0.0x | `SUPPRESSING_RISK` | Channel adaptive_baseline_distance produced tail surprise 0.62x above benign validation baseline |
| `spectral_entropy_drift` | 0.2000 | 1.0000 | 0.5000 | +0.0x | `SUPPRESSING_RISK` | Channel spectral_entropy_drift produced tail surprise 0.20x above benign validation baseline |

## 3. Temporal Progression Context
- **Entity Trajectory:** `NEW_ANOMALY`
- **Consecutive Anomalous Windows:** `1`
- **Recent Window Scores:** `[0.7771]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_1_SOC_TRIAGE_QUEUE`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)