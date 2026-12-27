# Incident Card: `INC-CIC-FRIDAY-BOTNET-FP`
**Domain:** `TRINETRA_Canonical_280D` | **Target Entity:** `MacroWindow_339` | **Confidence:** `MEDIUM`

## 1. Incident Overview
- **Window Interval:** `1970-01-02T04:15:00+00:00` to `1970-01-02T04:20:00+00:00`
- **Calibrated Score:** `0.7460` (Threshold: `0.6494`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_CANONICAL_280D`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `339`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `world_model_residual` | 0.7460 | baseline surprise 1.000 | +0.5x | -0.2540 | `DECREASES_RISK` | Signal world_model_residual produced tail surprise 0.75x (Δscore=-0.2540) relative to benign baseline |
| `adaptive_baseline_distance` | 0.5222 | baseline surprise 1.000 | +1.0x | -0.4778 | `DECREASES_RISK` | Signal adaptive_baseline_distance produced tail surprise 0.52x (Δscore=-0.4778) relative to benign baseline |
| `spectral_entropy_drift` | 0.3500 | baseline surprise 1.000 | +1.3x | -0.6500 | `DECREASES_RISK` | Signal spectral_entropy_drift produced tail surprise 0.35x (Δscore=-0.6500) relative to benign baseline |

## 3. Temporal Progression Context
- **Entity Trajectory:** `NEW_ANOMALY`
- **Consecutive Anomalous Windows:** `1`
- **Recent Window Scores:** `[0.746]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_1_SOC_TRIAGE_QUEUE`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)