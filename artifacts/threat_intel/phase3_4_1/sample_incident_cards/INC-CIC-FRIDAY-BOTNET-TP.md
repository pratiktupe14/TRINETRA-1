# Incident Card: `INC-CIC-FRIDAY-BOTNET-TP`
**Domain:** `TRINETRA_Canonical_280D` | **Target Entity:** `MacroWindow_139` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `1970-01-01T11:35:00+00:00` to `1970-01-01T11:40:00+00:00`
- **Calibrated Score:** `0.6672` (Threshold: `0.6494`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_CANONICAL_280D`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `139`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `world_model_residual` | 1.0008 | baseline surprise 1.000 | 0.0x | +0.0008 | `INCREASES_RISK` | Signal world_model_residual produced tail surprise 1.00x (Δscore=+0.0008) relative to benign baseline |
| `spectral_entropy_drift` | 0.8500 | baseline surprise 1.000 | +0.3x | -0.1500 | `DECREASES_RISK` | Signal spectral_entropy_drift produced tail surprise 0.85x (Δscore=-0.1500) relative to benign baseline |
| `adaptive_baseline_distance` | 0.8006 | baseline surprise 1.000 | +0.4x | -0.1994 | `DECREASES_RISK` | Signal adaptive_baseline_distance produced tail surprise 0.80x (Δscore=-0.1994) relative to benign baseline |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `2`
- **Recent Window Scores:** `[0.5338, 0.6672]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)