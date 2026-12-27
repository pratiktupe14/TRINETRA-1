# Incident Card: `INC-CIC-THURSDAY-INFIL-TP`
**Domain:** `TRINETRA_Canonical_280D` | **Target Entity:** `MacroWindow_4773` | **Confidence:** `MEDIUM`

## 1. Incident Overview
- **Window Interval:** `1970-01-17T13:45:00+00:00` to `1970-01-17T13:50:00+00:00`
- **Calibrated Score:** `0.6970` (Threshold: `0.6239`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_CANONICAL_280D`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `4773`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `world_model_residual` | 1.2546 | baseline surprise 1.000 | +0.5x | +0.2546 | `INCREASES_RISK` | Signal world_model_residual produced tail surprise 1.25x (Δscore=+0.2546) relative to benign baseline |
| `adaptive_baseline_distance` | 0.7667 | baseline surprise 1.000 | +0.5x | -0.2333 | `DECREASES_RISK` | Signal adaptive_baseline_distance produced tail surprise 0.77x (Δscore=-0.2333) relative to benign baseline |
| `spectral_entropy_drift` | 0.6500 | baseline surprise 1.000 | +0.7x | -0.3500 | `DECREASES_RISK` | Signal spectral_entropy_drift produced tail surprise 0.65x (Δscore=-0.3500) relative to benign baseline |

## 3. Temporal Progression Context
- **Entity Trajectory:** `NEW_ANOMALY`
- **Consecutive Anomalous Windows:** `1`
- **Recent Window Scores:** `[0.697]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_1_SOC_TRIAGE_QUEUE`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)