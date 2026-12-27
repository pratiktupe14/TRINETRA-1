# Incident Card: `INC-CIC-FRIDAY-BOTNET-TP`
**Domain:** `TRINETRA_Canonical_280D` | **Target Entity:** `MacroWindow_139` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `1970-01-01T11:35:00+00:00` to `1970-01-01T11:40:00+00:00`
- **Calibrated Score:** `0.6672` (Threshold: `0.6494`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_CANONICAL_280D`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `world_model_residual` | 1.0008 | 1.0000 | 0.5000 | +0.0x | `ELEVATED_RISK` | Channel world_model_residual produced tail surprise 1.00x above benign validation baseline |
| `spectral_entropy_drift` | 0.8500 | 1.0000 | 0.5000 | +0.0x | `SUPPRESSING_RISK` | Channel spectral_entropy_drift produced tail surprise 0.85x above benign validation baseline |
| `adaptive_baseline_distance` | 0.8006 | 1.0000 | 0.5000 | +0.0x | `SUPPRESSING_RISK` | Channel adaptive_baseline_distance produced tail surprise 0.80x above benign validation baseline |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `2`
- **Recent Window Scores:** `[0.5338, 0.6672]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)