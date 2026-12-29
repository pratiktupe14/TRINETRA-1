# Warning Probability Calibration (Fri-DDos K=10)

- **Status:** `CALIBRATION_EVALUATED`
- **Brier Score:** `0.3369`
- **Expected Calibration Error (ECE):** `0.4564`
- **Samples:** `2983`

Reliability bins show strong miscalibration/inversion in upper heuristic bins (e.g., predicted `0.632` had empirical rate `0.0025`). Post-hoc Platt/isotonic calibration fitted on validation sessions with genuine attack diversity is required before exposing calibrated probabilities to operators.
