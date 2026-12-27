# Incident Card: `INC-CIC-THURSDAY-INFIL-FP`
**Domain:** `TRINETRA_Canonical_280D` | **Target Entity:** `MacroWindow_926` | **Confidence:** `MEDIUM`

## 1. Incident Overview
- **Window Interval:** `1970-01-04T05:10:00+00:00` to `1970-01-04T05:15:00+00:00`
- **Calibrated Score:** `0.7771` (Threshold: `0.6239`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_CANONICAL_280D`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `926`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `world_model_residual` | 0.7771 | baseline surprise 1.000 | +0.4x | -0.2229 | `DECREASES_RISK` | Signal world_model_residual produced tail surprise 0.78x (Δscore=-0.2229) relative to benign baseline |
| `adaptive_baseline_distance` | 0.6217 | baseline surprise 1.000 | +0.8x | -0.3783 | `DECREASES_RISK` | Signal adaptive_baseline_distance produced tail surprise 0.62x (Δscore=-0.3783) relative to benign baseline |
| `spectral_entropy_drift` | 0.2000 | baseline surprise 1.000 | +1.6x | -0.8000 | `DECREASES_RISK` | Signal spectral_entropy_drift produced tail surprise 0.20x (Δscore=-0.8000) relative to benign baseline |

## 3. Temporal Progression Context
- **Entity Trajectory:** `NEW_ANOMALY`
- **Consecutive Anomalous Windows:** `1`
- **Recent Window Scores:** `[0.7771]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_1_SOC_TRIAGE_QUEUE`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)