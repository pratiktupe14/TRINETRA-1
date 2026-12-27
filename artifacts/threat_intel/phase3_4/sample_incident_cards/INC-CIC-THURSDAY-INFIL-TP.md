# Incident Card: `INC-CIC-THURSDAY-INFIL-TP`
**Domain:** `TRINETRA_Canonical_280D` | **Target Entity:** `MacroWindow_142` | **Confidence:** `LOW`

## 1. Incident Overview
- **Window Interval:** `1970-01-01T11:50:00+00:00` to `1970-01-01T11:55:00+00:00`
- **Calibrated Score:** `0.4520` (Threshold: `0.7850`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_CANONICAL_280D`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `world_model_residual` | 0.8500 | 1.0000 | 0.5000 | +0.0x | `SUPPRESSING_RISK` | Channel world_model_residual produced tail surprise 0.85x above benign validation baseline |
| `adaptive_baseline_distance` | 0.4200 | 1.0000 | 0.5000 | +0.0x | `SUPPRESSING_RISK` | Channel adaptive_baseline_distance produced tail surprise 0.42x above benign validation baseline |
| `spectral_entropy_drift` | 0.1500 | 1.0000 | 0.5000 | +0.0x | `SUPPRESSING_RISK` | Channel spectral_entropy_drift produced tail surprise 0.15x above benign validation baseline |

## 3. Temporal Progression Context
- **Entity Trajectory:** `NEW_ANOMALY`
- **Consecutive Anomalous Windows:** `1`
- **Recent Window Scores:** `[0.452]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_0_OBSERVE_MONITOR`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)